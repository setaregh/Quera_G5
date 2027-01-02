import { owns } from "@/features/cases/utils/owns";
import { CASES_PER_PAGE } from "@/features/support/constants/case-list";
import type {
  CaseListPage,
  CaseView,
} from "@/features/support/types/case-list";
import type { StaffCase } from "@/features/support/types/staff-case";

export function fakeCaseList(
  cases: StaffCase[],
  view: CaseView,
  userId: string,
): CaseListPage {
  const code = view.code.trim().toLowerCase();
  const found = cases.filter((c) => {
    if (view.kind && c.kind !== view.kind) return false;
    if (code) return c.code.toLowerCase() === code;
    return view.queue === "mine" ? owns(c, userId) : c.status === view.queue;
  });
  const start = (view.page - 1) * CASES_PER_PAGE;
  return {
    page: view.page,
    cases: found.slice(start, start + CASES_PER_PAGE),
    more: found.length > start + CASES_PER_PAGE,
    total: found.length,
  };
}
