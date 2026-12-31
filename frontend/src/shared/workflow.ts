import type { Session } from "./api";
export const types = {
  earbuds: "هندزفری",
  phone: "گوشی",
  bag: "کیف",
  wallet: "کیف پول",
  keys: "کلید",
  glasses: "عینک",
  clothing: "پوشاک",
  documents: "مدارک",
  other: "سایر",
};
export const states = {
  assistant: "دستیار هوشمند",
  waiting: "منتظر کارشناس",
  in_progress: "در حال پیگیری",
  closed: "بسته‌شده",
};
export const availability = {
  free: "آزاد",
  reserved: "رزروشده",
  delivered: "تحویل‌شده",
};
export type Kind = keyof typeof types;
export type Message = {
  id: string;
  sender: "passenger" | "operator" | "assistant" | "system";
  content: string;
  status: "streaming" | "failed" | "interrupted" | "complete";
  at: string;
};
type Staff = { id: string; name: string };
export type Ticket = {
  id: string;
  code: string;
  trip: string;
  kind: Kind;
  status: keyof typeof states;
  owner?: Staff;
  messages: Message[];
  version: number;
};
export type StaffCase = Ticket & {
  vehicle: string;
  ended: string;
  notes: string[];
  history: { actor: string; event: string; reason?: string; at: string }[];
  summary?: {
    id: string;
    text: string;
    stale: boolean;
    status: "generating" | "draft" | "approved" | "failed" | "rejected";
  };
};
export type Report = {
  code: string;
  vehicle: string;
  kind: Kind;
  place: string;
  found: string;
  mark: string;
  description: string;
};
export type Item = {
  id: string;
  reports: Report[];
  version: number;
  status: keyof typeof availability;
  reservation?: { id: string; ticket: string };
  matches: { ticket: string; why: string }[];
};
// UI projections only. Adapters must map actual server contracts when available.
export type Snapshot = { revision: number } & (
  | { role: "operator"; cases: StaffCase[]; items: Item[]; staff: Staff[] }
  | { role: "passenger"; cases: Ticket[] }
);
export type Action =
  | { type: "open"; trip: string; kind: Kind; text: string }
  | ({ ticket: string; version: number } & (
      | { type: "accept" | "escalate" | "summarize" }
      | { type: "send" | "note" | "close"; text: string }
      | { type: "handoff"; to: string }
      | { type: "stop" | "retry"; message: string }
      | { type: "approve" | "reject"; summary: string; text: string }
      | { type: "reserve"; item: string; itemVersion: number; reason: string }
      | { type: "deliver" | "cancel"; reservation: string; reason: string }
    ))
  | { type: "report"; report: Report; item?: string; version?: number }
  | { type: "merge"; item: string; other: string; version: number };
export type Run = (action: Action) => Promise<boolean>;

export interface Workflow {
  read(session: Session): Promise<Snapshot>;
  execute(
    session: Session,
    action: Action,
    id: string,
  ): Promise<{ ticket?: string }>;
  stream?(
    session: Session,
    message: string,
    signal: AbortSignal,
    onSnapshot: (data: Snapshot) => void,
  ): Promise<void>;
}
export const workflow: Workflow | undefined = undefined;
export function latest(old: Snapshot | undefined, next: Snapshot) {
  return old && old.revision >= next.revision ? old : next;
}
export function owns(c: Ticket, id: string) {
  return c.status === "in_progress" && c.owner?.id === id;
}
export const time = (value: string) =>
  new Date(value).toLocaleString("fa-IR", {
    timeZone: "Asia/Tehran",
    dateStyle: "medium",
    timeStyle: "short",
  });
