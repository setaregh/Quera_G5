import type { Kind, Ticket } from "@/features/cases/types/case";
import type { availabilityNames } from "@/features/inventory/constants/availability";
import type { MatchReason, Vehicle } from "./item";

export type Person = { id: string; full_name: string };

export type ServerReport = {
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

export type ServerReservation = {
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
  status: keyof typeof availabilityNames;
  reports: ServerReport[];
  reservation: ServerReservation | null;
};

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
