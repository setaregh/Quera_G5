import { Badge, type BadgeProps } from "@/components/ui/badge";
import {
  availabilityNames,
  availabilityVariants,
} from "@/features/inventory/constants/availability";
import type { FoundItem } from "@/features/inventory/types/item";

export function ItemStatusBadge({
  status,
  size,
}: {
  status: FoundItem["status"];
  size?: BadgeProps["size"];
}) {
  return (
    <Badge variant={availabilityVariants[status]} size={size}>
      {availabilityNames[status]}
    </Badge>
  );
}
