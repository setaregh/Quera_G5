import type { Kind, Ticket } from "@/features/cases/types/case";
import type { availabilityNames } from "@/features/inventory/constants/availability";

export type Vehicle = {
  id: string;
  plate: string;
  model: string;
  color: string;
};

export type MatchReason =
  "same_vehicle" | "same_type" | "same_day" | "shared_words";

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
  status: "active" | "delivered" | "cancelled";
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
  status: keyof typeof availabilityNames;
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
