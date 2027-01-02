import type {
  ReportAction,
  Reported,
  ReportFields,
} from "@/features/inventory/types/item-action";
import { post } from "@/lib/http/client";

type Receipt = { tracking_code: string; original_item_id: string };

const toBody = (fields: ReportFields) => ({
  vehicle_id: fields.vehicle,
  item_type: fields.kind,
  description: fields.description.trim(),
  found_place: fields.place.trim(),
  found_at: fields.found,
  private_mark: fields.mark.trim() || null,
});

export async function changeReport(
  token: string,
  action: ReportAction,
  id: string,
): Promise<Reported | undefined> {
  switch (action.type) {
    case "report": {
      const receipt = await post<Receipt>("driver-reports", token, {
        client_report_id: id,
        ...toBody(action.fields),
      });
      return { code: receipt.tracking_code, item: receipt.original_item_id };
    }
    case "edit":
      await post(`driver-reports/${action.report}/edit`, token, {
        item_version: action.itemVersion,
        ...toBody(action.fields),
      });
      return;
    case "merge":
      await post(`items/${action.item}/merge`, token, {
        client_action_id: id,
        other_item_id: action.other,
      });
  }
}
