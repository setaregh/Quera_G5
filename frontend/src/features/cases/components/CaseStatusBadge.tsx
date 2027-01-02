import { Badge, type BadgeProps } from "@/components/ui/badge";
import { statusVariants } from "@/features/cases/constants/status-variants";
import { statusNames } from "@/features/cases/constants/statuses";
import type { CaseStatus } from "@/features/cases/types/case";

export function CaseStatusBadge({
  status,
  size,
}: {
  status: CaseStatus;
  size?: BadgeProps["size"];
}) {
  return (
    <Badge variant={statusVariants[status]} size={size}>
      {statusNames[status]}
    </Badge>
  );
}
