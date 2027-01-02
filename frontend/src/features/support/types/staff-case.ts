import type { Kind, Ticket } from "@/features/cases/types/case";
import type { eventNames } from "@/features/support/constants/events";
import type { ChatSummary } from "./summary";

export type Staff = { id: string; name: string };
export type EventType = keyof typeof eventNames;

export type HeldItem = {
  item: string;
  codes: string[];
  kind: Kind;
  status: "active" | "delivered";
};

export type Note = { author: string; text: string; at: string };

export type CaseEvent = {
  type: EventType;
  actor: string;
  to?: string;
  reason?: string;
  at: string;
};

export type StaffCase = Ticket & {
  passenger: string;
  vehicle: { name: string; plate: string; driver: string };
  ended: string;
  notes: Note[];
  history: CaseEvent[];
  held: HeldItem[];
  summary?: ChatSummary | null;
};
