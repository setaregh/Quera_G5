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
export const events = {
  operator_requested: "درخواست کارشناس",
  accepted: "قبول پرونده",
  handed_off: "واگذاری پرونده",
  reserved: "رزرو وسیله",
  reservation_cancelled: "لغو رزرو",
  delivered: "تحویل وسیله",
  closed: "بستن پرونده",
};
export type Kind = keyof typeof types;
export type EventType = keyof typeof events;
export type Message = {
  id: string;
  sender: "passenger" | "operator" | "assistant" | "system";
  content: string;
  status: "streaming" | "failed" | "interrupted" | "complete";
  at: string;
};
export type Staff = { id: string; name: string };
export type Ticket = {
  id: string;
  code: string;
  trip: string;
  kind: Kind;
  status: keyof typeof states;
  owner?: { name: string; id?: string };
  messages: Message[];
  loading?: boolean;
  created?: string;
  version: number;
};
export type SummaryText = { details: string; points: string; question: string };
export type ChatSummary = {
  id: string;
  text: SummaryText;
  stale: boolean;
  status: "generating" | "draft" | "approved" | "failed" | "rejected";
  reviewer?: string;
  reviewedAt?: string;
  lastApproved?: ChatSummary;
};
export type StaffCase = Ticket & {
  passenger: string;
  vehicle: { name: string; plate: string; driver: string };
  ended: string;
  notes: { author: string; text: string; at: string }[];
  history: {
    type: EventType;
    actor: string;
    to?: string;
    reason?: string;
    at: string;
  }[];
  summary?: ChatSummary | null;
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
export type Queue = "waiting" | "mine" | "closed";
export type CaseView = {
  queue: Queue;
  code: string;
  kind: Kind | "";
  page: number;
};
export type CasePage = {
  view: CaseView;
  page: number;
  ids: string[];
  more: boolean;
  total: number;
};
export const CASES_PER_PAGE = 20;
export const firstView: CaseView = {
  queue: "waiting",
  code: "",
  kind: "",
  page: 1,
};
// UI projections only. Adapters must map actual server contracts when available.
export type Snapshot = { revision: number } & (
  | {
      role: "operator";
      cases: StaffCase[];
      list?: CasePage;
      items: Item[];
      staff: Staff[];
    }
  | { role: "passenger"; cases: Ticket[]; list?: Omit<CasePage, "total"> }
);
export type Action =
  | { type: "open"; trip: string; kind: Kind; text: string }
  | ({ ticket: string; version: number } & (
      | { type: "accept" | "escalate" }
      | { type: "summarize" }
      | { type: "send" | "note" | "close"; text: string }
      | { type: "handoff"; to: string }
      | { type: "stop" | "retry"; message: string }
      | { type: "approve"; summary: string; text: SummaryText }
      | { type: "reject"; summary: string }
      | { type: "reserve"; item: string; itemVersion: number; reason: string }
      | { type: "deliver" | "cancel"; reservation: string; reason: string }
    ))
  | {
      type: "report";
      vehicleId?: string;
      report: Report;
      item?: string;
      version?: number;
    }
  | { type: "merge"; item: string; other: string; version: number };
export type Run = (action: Action) => Promise<boolean>;

export type Section = "items";
export interface Workflow {
  missing?: Section[];
  read(session: Session, view: CaseView, open: string): Promise<Snapshot>;
  execute(
    session: Session,
    action: Action,
    id: string,
  ): Promise<{ ticket?: string; reportCode?: string; replyError?: unknown }>;
  stream?(
    session: Session,
    ticket: string,
    message: string,
    signal: AbortSignal,
    onSnapshot: (data: Snapshot) => void,
  ): Promise<void>;
}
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
