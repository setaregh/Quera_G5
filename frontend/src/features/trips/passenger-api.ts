import { HttpError, request, type Session } from "../../shared/api";
import type {
  Ticket,
  Message,
  Workflow,
  Snapshot,
} from "../../shared/workflow";
import { followReply } from "../cases/reply-stream";

type CaseRow = {
  id: string;
  tracking_code: string;
  trip_id: string;
  item_type: Ticket["kind"];
  status: Ticket["status"];
  version: number;
  assigned_operator: { full_name: string } | null;
};
type ChatRow = CaseRow & {
  messages: {
    id: string;
    seq: number;
    sender_type: Message["sender"];
    content: string;
    status: Message["status"];
    created_at: string;
  }[];
};

type Store = { revision: number; cases: Map<string, Ticket> };
const stores = new WeakMap<Session, Store>();
function storeFor(session: Session) {
  let store = stores.get(session);
  if (!store) {
    store = { revision: 0, cases: new Map() };
    stores.set(session, store);
  }
  return store;
}
function snapshot(store: Store): Extract<Snapshot, { role: "passenger" }> {
  return {
    role: "passenger",
    revision: ++store.revision,
    cases: [...store.cases.values()],
  };
}

function update(store: Store, row: CaseRow | ChatRow) {
  const old = store.cases.get(row.id);
  if (old && row.version < old.version) return;
  const previous = new Map(old?.messages.map((m) => [m.id, m]));
  const messages: Message[] =
    "messages" in row
      ? row.messages
          .slice()
          .sort((a, b) => a.seq - b.seq)
          .map((m) => {
            const known = previous.get(m.id);
            // A streaming update may arrive after a newer delta or a terminal event at the same version.
            if (
              known &&
              m.status === "streaming" &&
              (known.status !== "streaming" ||
                known.content.length > m.content.length)
            )
              return known;
            return {
              id: m.id,
              sender: m.sender_type,
              status: m.status,
              content: m.content,
              at: m.created_at,
            };
          })
      : (old?.messages ?? []);
  store.cases.set(row.id, {
    id: row.id,
    code: row.tracking_code,
    trip: row.trip_id,
    kind: row.item_type,
    status: row.status,
    version: row.version,
    owner: row.assigned_operator
      ? { name: row.assigned_operator.full_name }
      : undefined,
    messages,
  });
}

export const passengerWorkflow: Workflow = {
  async read(session, _view, open) {
    const store = storeFor(session);
    if (open)
      update(store, await request<ChatRow>("cases/" + open, session.token));
    else {
      const rows = await request<CaseRow[]>("cases", session.token);
      for (const row of rows) update(store, row);
      return {
        ...snapshot(store),
        cases: rows.map((row) => store.cases.get(row.id)!),
      };
    }
    return snapshot(store);
  },
  async execute(session, action, id) {
    const token = session.token;
    if (action.type === "open") {
      const created = await request<{ id: string }>("cases", token, {
        trip_id: action.trip,
        item_type: action.kind,
        summary: action.text,
        client_message_id: id,
      });
      try {
        await request(
          "cases/" + created.id + "/reply",
          token,
          undefined,
          "POST",
        );
      } catch (replyError) {
        return { ticket: created.id, replyError };
      }
      return { ticket: created.id };
    }
    if (!("ticket" in action)) throw new HttpError(501, "not_connected");
    const base = "cases/" + action.ticket + "/";
    switch (action.type) {
      case "send":
        await request(base + "messages", token, {
          content: action.text,
          client_message_id: id,
        });
        break;
      case "escalate":
        await request(base + "operator-request", token, {
          client_action_id: id,
        });
        break;
      case "stop":
      case "retry":
        await request(
          base + (action.type === "stop" ? "stop" : "reply"),
          token,
          undefined,
          "POST",
        );
        break;
      default:
        throw new HttpError(501, "not_connected");
    }
    return {};
  },
  async stream(session, ticket, id, signal, publish) {
    const store = storeFor(session);
    const initial = store.cases.get(ticket)?.messages.find((m) => m.id === id);
    if (!initial) return;
    await followReply(
      session.token,
      ticket,
      id,
      initial.content,
      signal,
      (content, status) => {
        const current = store.cases.get(ticket);
        if (
          !current ||
          signal.aborted ||
          !["waiting", "assistant"].includes(current.status)
        )
          return;
        const reply = current.messages.find((m) => m.id === id);
        if (
          !reply ||
          reply.status !== "streaming" ||
          content.length < reply.content.length
        )
          return;
        const messages = current.messages.map((m) =>
          m === reply ? { ...m, content, status } : m,
        );
        store.cases.set(ticket, { ...current, messages });
        publish(snapshot(store));
      },
    );
  },
};
