import type { CaseView } from "@/features/support/types/case-list";

export const CASES_PER_PAGE = 20;
export const LAST_OFFSET = 10_000;
export const LONGEST_CODE = 20;

export const firstView: CaseView = {
  queue: "waiting",
  code: "",
  kind: "",
  page: 1,
};
