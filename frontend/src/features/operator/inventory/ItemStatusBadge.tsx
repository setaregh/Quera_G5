import { StatusBadge } from "../../../design-system";
import { availability, type Item } from "../../../shared/workflow";

export function ItemStatusBadge({ status }: { status: Item["status"] }) {
  const tone = {
    free: "neutral",
    reserved: "info",
    delivered: "success",
  } as const;
  return <StatusBadge tone={tone[status]}>{availability[status]}</StatusBadge>;
}
