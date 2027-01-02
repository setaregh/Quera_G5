import { addressOf, choiceIn, pageIn, type Address } from "@/lib/address";
import { firstView } from "@/features/support/constants/case-list";
import { queueNames } from "@/features/support/constants/queues";
import { kindNames } from "@/features/cases/constants/kinds";
import type { CaseView } from "@/features/support/types/case-list";

export const caseViewOf = (query: Address["query"]): CaseView => ({
  queue: choiceIn(query, "queue", queueNames) || firstView.queue,
  code: query.get("code") ?? "",
  kind: choiceIn(query, "kind", kindNames),
  page: pageIn(query),
});

export const caseViewHref = (path: string[], view: CaseView) =>
  addressOf(`/${path.join("/")}`, {
    queue: view.queue === firstView.queue ? undefined : view.queue,
    code: view.code,
    kind: view.kind,
    page: view.page > 1 ? view.page : undefined,
  });
