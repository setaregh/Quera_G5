import {
  addressOf,
  choiceIn,
  pageIn,
  type Address,
} from "../../../shared/address";
import {
  firstView,
  queues,
  types,
  type CaseView,
} from "../../../shared/workflow";

export const caseViewOf = (query: Address["query"]): CaseView => ({
  queue: choiceIn(query, "queue", queues) || firstView.queue,
  code: query.get("code") ?? "",
  kind: choiceIn(query, "kind", types),
  page: pageIn(query),
});

export const caseViewHref = (path: string[], view: CaseView) =>
  addressOf(`/${path.join("/")}`, {
    queue: view.queue === firstView.queue ? undefined : view.queue,
    code: view.code,
    kind: view.kind,
    page: view.page > 1 ? view.page : undefined,
  });
