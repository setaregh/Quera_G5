import { StatusBadge } from "../../../design-system";
import { availability } from "../../../shared/workflow";
import type { FoundItem } from "./item";

const tones = {
  free: "neutral",
  reserved: "warning",
  delivered: "success",
} as const;

export function ItemStatusBadge({
  status,
  small,
}: {
  status: FoundItem["status"];
  small?: boolean;
}) {
  return (
    <StatusBadge tone={tones[status]} small={small}>
      {availability[status]}
    </StatusBadge>
  );
}
