import type { CaseView } from "@/features/support/types/case-list";

const all = ["support"] as const;

export const supportKeys = {
  all,
  list: (view: CaseView) => [...all, "cases", view] as const,
  case: (id: string) => [...all, "case", id] as const,
  summary: (id: string) => [...all, "summary", id] as const,
  operators: [...all, "operators"] as const,
};
