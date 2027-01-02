import { HttpError, isNotFound, request, type Session } from "../../shared/api";
import type {
  Action,
  CaseView,
  Snapshot,
  Ticket,
  Workflow,
} from "../../shared/workflow";
import { isOlder } from "../cases/isOlder";
import { followReply } from "../cases/reply-stream";
import {
  toChat,
  toTicket,
  type PassengerCase,
  type PassengerChat,
} from "./passenger-case";

const PASSENGER_CASES_PER_PAGE = 10;

type Store = {
  reads: number;
  newest?: {
    read: number;
    view: CaseView;
    cases: PassengerCase[];
    more: boolean;
    open: string;
    missing: string;
  };
  chats: Map<string, Ticket>;
};
const stores = new WeakMap<Session, Store>();
let revision = 0;

function storeOf(session: Session): Store {
  const store = stores.get(session) ?? {
    reads: 0,
    chats: new Map(),
  };
  stores.set(session, store);
  return store;
}

function keepNewest(store: Store, next: Ticket) {
  const shown = store.chats.get(next.id);
  if (!shown || !isOlder(next, shown)) store.chats.set(next.id, next);
}

function snapshotOf({ newest, chats }: Store): Snapshot {
  if (!newest) return { role: "passenger", revision: ++revision, cases: [] };
  const { view, cases, more, open, missing } = newest;
  const opened = chats.get(open);
  const listed = cases.map((c) => {
    const chat = chats.get(c.id);
    return chat && chat.version >= c.version
      ? chat
      : toTicket(c, chat?.messages);
  });
  const ids = cases.map(({ id }) => id);
  return {
    role: "passenger",
    revision: ++revision,
    cases: opened && !ids.includes(open) ? [...listed, opened] : listed,
    missing,
    list: { view, page: view.page, ids, more },
  };
}

function listCases(token: string, filters: Record<string, string | number>) {
  const query = new URLSearchParams(
    Object.entries(filters).map(([name, value]) => [name, String(value)]),
  );
  return request<PassengerCase[]>(`cases?${query}`, token);
}

export async function listTripCases(
  token: string,
  tripId: string,
  limit: number,
  offset = 0,
) {
  const found = await listCases(token, { trip_id: tripId, limit, offset });
  return found.map((c) => toTicket(c));
}

async function loadChat(store: Store, token: string, id: string) {
  try {
    const chat = await request<PassengerChat>(`cases/${id}`, token);
    keepNewest(store, toChat(chat));
    return "";
  } catch (error) {
    if (isNotFound(error)) return id;
    throw error;
  }
}

const askAssistant = (token: string, id: string) =>
  request(`cases/${id}/reply`, token, undefined, "POST");

async function openCase(
  token: string,
  action: Extract<Action, { type: "open" }>,
  id: string,
) {
  const created = await request<{ id: string }>("cases", token, {
    trip_id: action.trip,
    item_type: action.kind,
    summary: action.text,
    client_message_id: id,
  });
  try {
    await askAssistant(token, created.id);
  } catch (replyError) {
    return { ticket: created.id, replyError };
  }
  return { ticket: created.id };
}

export const passengerWorkflow: Workflow = {
  async read(session, view, open) {
    const store = storeOf(session);
    const read = ++store.reads;
    const [cases, missing] = await Promise.all([
      listCases(session.token, {
        limit: PASSENGER_CASES_PER_PAGE + 1,
        offset: (view.page - 1) * PASSENGER_CASES_PER_PAGE,
      }),
      open ? loadChat(store, session.token, open) : "",
    ]);
    if (!store.newest || store.newest.read < read)
      store.newest = {
        read,
        view,
        cases: cases.slice(0, PASSENGER_CASES_PER_PAGE),
        more: cases.length > PASSENGER_CASES_PER_PAGE,
        open,
        missing,
      };
    return snapshotOf(store);
  },
  async execute(session, action, id) {
    const { token } = session;
    if (action.type === "open") return openCase(token, action, id);
    if (!("ticket" in action)) throw new HttpError(501, "not_connected");
    const path = `cases/${action.ticket}`;
    switch (action.type) {
      case "send":
        await request(`${path}/messages`, token, {
          client_message_id: id,
          content: action.text,
        });
        return {};
      case "retry":
        await askAssistant(token, action.ticket);
        return {};
      case "stop":
        await request(`${path}/stop`, token, undefined, "POST");
        return {};
      case "escalate":
        await request(`${path}/operator-request`, token, {
          client_action_id: id,
        });
        return {};
      default:
        throw new HttpError(501, "not_connected");
    }
  },
  async stream(session, ticket, message, signal, onSnapshot) {
    const store = storeOf(session);
    const { token } = session;
    const replyOf = (chat?: Ticket) =>
      chat?.messages.find(({ id }) => id === message);
    const started = replyOf(store.chats.get(ticket));
    if (!started) return;
    await followReply(
      token,
      ticket,
      message,
      started.content,
      signal,
      (content, status) => {
        const chat = store.chats.get(ticket);
        const reply = replyOf(chat);
        if (
          !chat ||
          signal.aborted ||
          reply?.status !== "streaming" ||
          content.length < reply.content.length
        )
          return;
        store.chats.set(ticket, {
          ...chat,
          messages: chat.messages.map((m) =>
            m === reply ? { ...m, content, status } : m,
          ),
        });
        onSnapshot(snapshotOf(store));
      },
    );
  },
};
