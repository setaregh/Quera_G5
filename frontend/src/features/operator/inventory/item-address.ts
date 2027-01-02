import {
  addressOf,
  choiceIn,
  pageIn,
  type Address,
} from "../../../shared/address";
import { availability, types } from "../../../shared/workflow";
import type { ItemView } from "./inventory-api";

export const itemViewOf = (query: Address["query"]): ItemView => ({
  code: query.get("code") ?? "",
  vehicle: query.get("vehicle") ?? "",
  kind: choiceIn(query, "kind", types),
  status: choiceIn(query, "status", availability),
  page: pageIn(query),
});

export const itemViewHref = (path: string[], view: ItemView) =>
  addressOf(`/${path.join("/")}`, {
    code: view.code,
    vehicle: view.vehicle,
    kind: view.kind,
    status: view.status,
    page: view.page > 1 ? view.page : undefined,
  });

export function openedItem([, id = "", part, report = ""]: string[]) {
  const adding = id === "new";
  return {
    adding,
    item: adding ? "" : id,
    editedReport: part === "edit" ? report : "",
  };
}
