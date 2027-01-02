import type { availability, Kind, Ticket } from "../../../shared/workflow";

type Person = { id: string; full_name: string };
export type Vehicle = {
  id: string;
  plate: string;
  model: string;
  color: string;
};
type ServerReport = {
  id: string;
  tracking_code: string;
  vehicle: Vehicle & { driver_name: string };
  item_type: Kind;
  description: string;
  found_place: string;
  found_at: string;
  created_by: Person;
  private_mark?: string | null;
};
type ServerReservation = {
  id: string;
  status: "active" | "delivered" | "cancelled";
  case: {
    id: string;
    tracking_code: string;
    assigned_operator: Person | null;
  };
  reserve_reason: string;
  reserved_by: Person;
  reserved_at: string;
  cancel_reason: string | null;
  ended_by: Person | null;
  ended_at: string | null;
};
export type ServerItem = {
  id: string;
  version: number;
  status: keyof typeof availability;
  reports: ServerReport[];
  reservation: ServerReservation | null;
};
export type MatchReason =
  "same_vehicle" | "same_type" | "same_day" | "shared_words";
type ServerMatch = {
  id: string;
  tracking_code: string;
  item_type: Kind;
  status: Ticket["status"];
  assigned_operator: Person | null;
  passenger: Person;
  vehicle: Vehicle;
  trip_ended_at: string;
  description: string;
  last_message: { id: string; content: string; created_at: string };
  reasons: MatchReason[];
  shared_words: string[];
};
export type ServerItemDetail = ServerItem & {
  past_reservations: ServerReservation[];
  matches: ServerMatch[];
};

export type ItemReport = {
  id: string;
  code: string;
  vehicle: Vehicle;
  driver: string;
  kind: Kind;
  description: string;
  place: string;
  found: string;
  by: string;
  mark: string;
};
export type ItemReservation = {
  id: string;
  status: ServerReservation["status"];
  ticket: string;
  code: string;
  owner?: { id: string; name: string };
  reason: string;
  by: string;
  at: string;
  cancelReason?: string;
  endedBy?: string;
  endedAt?: string;
};
export type FoundItem = {
  id: string;
  version: number;
  status: ServerItem["status"];
  reports: ItemReport[];
  reservation?: ItemReservation;
};
export type Match = {
  id: string;
  code: string;
  kind: Kind;
  status: Ticket["status"];
  owner?: { id: string; name: string };
  passenger: string;
  vehicle: Vehicle;
  ended: string;
  description: string;
  last: { id: string; text: string; at: string };
  reasons: MatchReason[];
  words: string[];
};
export type ItemDetails = FoundItem & {
  past: ItemReservation[];
  matches: Match[];
};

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

export const codesOf = ({ reports }: FoundItem) =>
  reports.map(({ code }) => code).join(" / ");
export const vehicleName = ({ model, color }: Vehicle) => `${model} ${color}`;
