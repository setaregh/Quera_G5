import type {
  ChatSummary,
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
  reservations: {
    status: "active" | "delivered";
    item: {
      id: string;
      reports: { tracking_code: string; item_type: Kind }[];
    };
  }[];
  events: {
    event_type: EventType;
    actor: Person;
    to_operator: Person | null;
    reason: string | null;
    created_at: string;
  }[];
};
type SummaryVersion = {
  id: string;
  status: ChatSummary["status"];
  is_outdated: boolean;
  item_details: string | null;
  open_points: string | null;
  next_question: string | null;
  reviewed_by: Person | null;
  reviewed_at: string | null;
};
export type ServerSummary = SummaryVersion & {
  last_approved: SummaryVersion | null;
};

const toVersion = (s: SummaryVersion): ChatSummary => ({
  id: s.id,
  status: s.status,
  stale: s.is_outdated,
  text: {
    details: s.item_details ?? "",
    points: s.open_points ?? "",
    question: s.next_question ?? "",
  },
  reviewer: s.reviewed_by?.full_name,
  reviewedAt: s.reviewed_at ?? undefined,
});

export const toSummary = (s: ServerSummary): ChatSummary => ({
  ...toVersion(s),
  lastApproved: s.last_approved ? toVersion(s.last_approved) : undefined,
});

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
    held: c.reservations.map(({ status, item }) => ({
      status,
      item: item.id,
      codes: item.reports.map((r) => r.tracking_code),
      kind: item.reports[0].item_type,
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
