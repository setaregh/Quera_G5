import type { SummaryText } from "./summary";

export type SummaryAction = { ticket: string } & (
  | { type: "summarize" }
  | { type: "approve"; summary: string; text: SummaryText }
  | { type: "reject"; summary: string }
);

export type CaseAction = { ticket: string } & (
  | { type: "accept" }
  | { type: "send" | "note" | "close"; text: string }
  | { type: "handoff"; to: string }
);

export type SupportAction = CaseAction | SummaryAction;

export type RunSupportAction = (action: SupportAction) => Promise<boolean>;
