import type { CaseStatus } from "@/features/cases/types/case";

export const statusVariants = {
  assistant: "assistant",
  waiting: "warning",
  in_progress: "info",
  closed: "neutral",
} as const satisfies Record<CaseStatus, string>;
