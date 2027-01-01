import { HttpError, request, type Session } from "../../shared/api";
import type { Ticket, Workflow } from "../../shared/workflow";

type Receipt = {
  id: string;
  tracking_code: string;
  trip_id: string;
  item_type: Ticket["kind"];
  status: Ticket["status"];
  created_at: string;
};

// Until a passenger read endpoint exists, show only acknowledged reports from this session.
const receipts = new WeakMap<Session, Ticket[]>();

export const passengerWorkflow: Workflow = {
  missing: ["chat"],
  async read(session) {
    const cases = receipts.get(session) ?? [];
    return {
      role: "passenger",
      revision: cases.reduce((sum, c) => sum + c.version, 0),
      cases,
    };
  },
  async execute(session, action, id) {
    const cases = receipts.get(session) ?? [];
    if (action.type === "open") {
      const result = await request<Receipt>("cases", session.token, {
        trip_id: action.trip,
        item_type: action.kind,
        summary: action.text,
        client_message_id: id,
      });
      const ticket: Ticket = {
        id: result.id,
        code: result.tracking_code,
        trip: result.trip_id,
        kind: result.item_type,
        status: result.status,
        version: 1,
        messages: [
          {
            id,
            sender: "passenger",
            content: action.text,
            status: "complete",
            at: result.created_at,
          },
        ],
      };
      if (!cases.some((c) => c.id === ticket.id))
        receipts.set(session, [ticket, ...cases]);
      return { ticket: result.id };
    }
    if (action.type === "escalate") {
      const result = await request<Pick<Receipt, "id" | "status">>(
        `cases/${action.ticket}/operator-request`,
        session.token,
        { client_action_id: id },
      );
      receipts.set(
        session,
        cases.map((c) =>
          c.id === result.id
            ? { ...c, status: result.status, version: c.version + 1 }
            : c,
        ),
      );
      return {};
    }
    throw new HttpError(501, "not_connected");
  },
};
