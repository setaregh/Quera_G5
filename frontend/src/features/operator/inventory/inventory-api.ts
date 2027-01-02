import { request, requestPage } from "../../../shared/api";
import type { Action, Kind, ReportFields } from "../../../shared/workflow";
import {
  toItem,
  toItemDetails,
  type FoundItem,
  type ServerItem,
  type ServerItemDetail,
} from "./item";

export const ITEMS_PER_PAGE = 20;
export type ItemView = {
  code: string;
  vehicle: string;
  kind: Kind | "";
  status: FoundItem["status"] | "";
  page: number;
};
export const firstItemView: ItemView = {
  code: "",
  vehicle: "",
  kind: "",
  status: "",
  page: 1,
};

export async function listItems(token: string, view: ItemView) {
  const query = new URLSearchParams({
    limit: String(ITEMS_PER_PAGE),
    offset: String((view.page - 1) * ITEMS_PER_PAGE),
  });
  if (view.code.trim()) query.set("tracking_code", view.code.trim());
  if (view.vehicle.trim()) query.set("vehicle", view.vehicle.trim());
  if (view.kind) query.set("item_type", view.kind);
  if (view.status) query.set("status", view.status);
  const { rows, total } = await requestPage<ServerItem>(
    `items?${query}`,
    token,
  );
  return { items: rows.map(toItem), total };
}

export async function getItem(token: string, id: string) {
  return toItemDetails(await request<ServerItemDetail>(`items/${id}`, token));
}

const toBody = (fields: ReportFields) => ({
  vehicle_id: fields.vehicle,
  item_type: fields.kind,
  description: fields.description.trim(),
  found_place: fields.place.trim(),
  found_at: fields.found,
  private_mark: fields.mark.trim() || null,
});

export async function changeItem(
  token: string,
  action: Extract<Action, { type: "report" | "edit" | "merge" }>,
  id: string,
) {
  if (action.type === "report") {
    const receipt = await request<{
      tracking_code: string;
      original_item_id: string;
    }>("driver-reports", token, {
      client_report_id: id,
      ...toBody(action.fields),
    });
    const { tracking_code: code, original_item_id: item } = receipt;
    return { reported: { code, item } };
  }
  if (action.type === "edit")
    await request(`driver-reports/${action.report}/edit`, token, {
      item_version: action.itemVersion,
      ...toBody(action.fields),
    });
  else
    await request(`items/${action.item}/merge`, token, {
      client_action_id: id,
      other_item_id: action.other,
    });
  return {};
}
