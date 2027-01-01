import type {
  EventType,
  Kind,
  Message,
  StaffCase,
  Ticket,
} from "../../../shared/workflow";

export type Person = { id: string; full_name: string };
export type CaseSummary = { id: string; version: number };
export type CaseDetail = CaseSummary & {
  tracking_code: string;
  item_type: Kind;
  status: Ticket["status"];
  assigned_operator: Person | null;
  trip: {
    id: string;
    ended_at: string;
    passenger: Person;
    vehicle: {
      plate: string;
      model: string;
      color: string;
      driver_name: string;
    };
  };
  messages: {
    id: string;
    sender_type: Message["sender"];
    content: string;
    status: Message["status"];
    created_at: string;
  }[];
  notes: { author: Person; content: string; created_at: string }[];
  events: {
    event_type: EventType;
    actor: Person;
    to_operator: Person | null;
    reason: string | null;
    created_at: string;
  }[];
};
export function toStaffCase(c: CaseDetail): StaffCase {
  const { vehicle } = c.trip;
  return {
    id: c.id,
    code: c.tracking_code,
    trip: c.trip.id,
    kind: c.item_type,
    status: c.status,
    owner: c.assigned_operator
      ? { id: c.assigned_operator.id, name: c.assigned_operator.full_name }
      : undefined,
    version: c.version,
    passenger: c.trip.passenger.full_name,
    vehicle: {
      name: `${vehicle.model} ${vehicle.color}`,
      plate: vehicle.plate,
      driver: vehicle.driver_name,
    },
    ended: c.trip.ended_at,
    messages: c.messages.map((m) => ({
      id: m.id,
      sender: m.sender_type,
      content: m.content,
      status: m.status,
      at: m.created_at,
    })),
    notes: c.notes.map((n) => ({
      author: n.author.full_name,
      text: n.content,
      at: n.created_at,
    })),
    history: c.events.map((e) => ({
      type: e.event_type,
      actor: e.actor.full_name,
      to: e.to_operator?.full_name,
      reason: e.reason ?? undefined,
      at: e.created_at,
    })),
  };
}
