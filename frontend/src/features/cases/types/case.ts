import type { kindNames } from "@/features/cases/constants/kinds";
import type { statusNames } from "@/features/cases/constants/statuses";

export type Kind = keyof typeof kindNames;
export type CaseStatus = keyof typeof statusNames;

export type Message = {
  id: string;
  sender: "passenger" | "operator" | "assistant" | "system";
  content: string;
  status: "streaming" | "failed" | "interrupted" | "complete";
  at: string;
};

export type Ticket = {
  id: string;
  code: string;
  trip: string;
  kind: Kind;
  status: CaseStatus;
  owner?: { name: string; id?: string };
  messages: Message[];
  loading?: boolean;
  listedAt?: string;
  version: number;
};
