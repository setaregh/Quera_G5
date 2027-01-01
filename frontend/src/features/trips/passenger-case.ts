import type { Kind, Message, Ticket } from "../../shared/workflow";

export type PassengerCase = {
  id: string;
  version: number;
  tracking_code: string;
  trip_id: string;
  item_type: Kind;
  status: Ticket["status"];
  assigned_operator: { full_name: string } | null;
  created_at: string;
};
export type PassengerChat = PassengerCase & {
  messages: {
    id: string;
    seq: number;
    sender_type: Message["sender"];
    content: string;
    status: Message["status"];
    created_at: string;
  }[];
};

export function toTicket(c: PassengerCase, messages?: Message[]): Ticket {
  return {
    id: c.id,
    code: c.tracking_code,
    trip: c.trip_id,
    kind: c.item_type,
    status: c.status,
    owner: c.assigned_operator
      ? { name: c.assigned_operator.full_name }
      : undefined,
    version: c.version,
    created: c.created_at,
    messages: messages ?? [],
    loading: !messages,
  };
}

export const toChat = (c: PassengerChat): Ticket =>
  toTicket(
    c,
    c.messages
      .slice()
      .sort((a, b) => a.seq - b.seq)
      .map((m) => ({
        id: m.id,
        sender: m.sender_type,
        content: m.content,
        status: m.status,
        at: m.created_at,
      })),
  );
