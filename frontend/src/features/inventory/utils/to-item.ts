import type {
  FoundItem,
  ItemDetails,
  ItemReport,
  ItemReservation,
} from "@/features/inventory/types/item";
import type {
  Person,
  ServerItem,
  ServerItemDetail,
  ServerReport,
  ServerReservation,
} from "@/features/inventory/types/server-item";

const toOwner = (person: Person | null) =>
  person ? { id: person.id, name: person.full_name } : undefined;

const toReport = (r: ServerReport): ItemReport => ({
  id: r.id,
  code: r.tracking_code,
  vehicle: r.vehicle,
  driver: r.vehicle.driver_name,
  kind: r.item_type,
  description: r.description,
  place: r.found_place,
  found: r.found_at,
  by: r.created_by.full_name,
  mark: r.private_mark ?? "",
});

const toReservation = (r: ServerReservation): ItemReservation => ({
  id: r.id,
  status: r.status,
  ticket: r.case.id,
  code: r.case.tracking_code,
  owner: toOwner(r.case.assigned_operator),
  reason: r.reserve_reason,
  by: r.reserved_by.full_name,
  at: r.reserved_at,
  cancelReason: r.cancel_reason ?? undefined,
  endedBy: r.ended_by?.full_name,
  endedAt: r.ended_at ?? undefined,
});

export const toItem = (item: ServerItem): FoundItem => ({
  id: item.id,
  version: item.version,
  status: item.status,
  reports: item.reports.map(toReport),
  reservation: item.reservation ? toReservation(item.reservation) : undefined,
});

export const toItemDetails = (item: ServerItemDetail): ItemDetails => ({
  ...toItem(item),
  past: item.past_reservations.map(toReservation),
  matches: item.matches.map((m) => ({
    id: m.id,
    code: m.tracking_code,
    kind: m.item_type,
    status: m.status,
    owner: toOwner(m.assigned_operator),
    passenger: m.passenger.full_name,
    vehicle: m.vehicle,
    ended: m.trip_ended_at,
    description: m.description,
    last: {
      id: m.last_message.id,
      text: m.last_message.content,
      at: m.last_message.created_at,
    },
    reasons: m.reasons,
    words: m.shared_words,
  })),
});
