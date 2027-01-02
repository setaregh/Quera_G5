import type { Ticket } from "@/features/cases/types/case";
import type {
  PassengerCase,
  PassengerChat,
} from "@/features/trips/types/server-case";

export const toTicket = (c: PassengerCase): Ticket => ({
  id: c.id,
  code: c.tracking_code,
  trip: c.trip_id,
  kind: c.item_type,
  status: c.status,
  owner: c.assigned_operator
    ? { name: c.assigned_operator.full_name }
    : undefined,
  version: c.version,
  listedAt: c.created_at,
  messages: [],
  loading: true,
});

export const toChat = (c: PassengerChat): Ticket => ({
  ...toTicket(c),
  loading: false,
  messages: c.messages
    .slice()
    .sort((a, b) => a.seq - b.seq)
    .map((m) => ({
      id: m.id,
      sender: m.sender_type,
      content: m.content,
      status: m.status,
      at: m.created_at,
    })),
});
