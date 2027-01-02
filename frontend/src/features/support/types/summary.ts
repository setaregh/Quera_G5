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

export type SummaryDraft = { summary: string; text: SummaryText };
