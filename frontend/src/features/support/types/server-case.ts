import type { Kind, Message, Ticket } from "@/features/cases/types/case";
import type { EventType } from "./staff-case";
import type { ChatSummary } from "./summary";

export type Person = { id: string; full_name: string };

export type ServerCase = {
  id: string;
  version: number;
  tracking_code: string;
  item_type: Kind;
  status: Ticket["status"];
  assigned_operator: Person | null;
  updated_at: string;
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
};

export type ServerCaseDetail = ServerCase & {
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
