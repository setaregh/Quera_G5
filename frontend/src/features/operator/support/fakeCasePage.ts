import {
  CASES_PER_PAGE,
  owns,
  type CasePage,
  type CaseView,
  type StaffCase,
} from "../../../shared/workflow";

export function fakeCasePage(
  cases: StaffCase[],
  view: CaseView,
  userId: string,
): CasePage {
  const code = view.code.trim().toLowerCase();
  const found = cases.filter((c) => {
    if (view.kind && c.kind !== view.kind) return false;
    if (code) return c.code.toLowerCase() === code;
    return view.queue === "mine" ? owns(c, userId) : c.status === view.queue;
  });
  const start = (view.page - 1) * CASES_PER_PAGE;
  return {
    view,
    page: view.page,
    ids: found.slice(start, start + CASES_PER_PAGE).map((c) => c.id),
    more: found.length > start + CASES_PER_PAGE,
    total: found.length,
  };
}
