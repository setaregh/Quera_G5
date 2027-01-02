import type {
  Person,
  ServerCase,
  ServerCaseDetail,
} from "@/features/support/types/server-case";
import type { Staff, StaffCase } from "@/features/support/types/staff-case";

export const toStaff = (person: Person): Staff => ({
  id: person.id,
  name: person.full_name,
});

export function toListedCase(c: ServerCase): StaffCase {
  const { vehicle } = c.trip;
  return {
    id: c.id,
    code: c.tracking_code,
    trip: c.trip.id,
    kind: c.item_type,
    status: c.status,
    owner: c.assigned_operator ? toStaff(c.assigned_operator) : undefined,
    version: c.version,
    listedAt: c.updated_at,
    loading: true,
    passenger: c.trip.passenger.full_name,
    vehicle: {
      name: `${vehicle.model} ${vehicle.color}`,
      plate: vehicle.plate,
      driver: vehicle.driver_name,
    },
    ended: c.trip.ended_at,
    messages: [],
    notes: [],
    held: [],
    history: [],
  };
}

export const toStaffCase = (c: ServerCaseDetail): StaffCase => ({
  ...toListedCase(c),
  loading: false,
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
});
