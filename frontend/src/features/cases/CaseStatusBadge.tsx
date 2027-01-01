import { StatusBadge } from "../../design-system";
import { states, type Ticket } from "../../shared/workflow";

export function CaseStatusBadge({
  status,
  small,
}: {
  status: Ticket["status"];
  small?: boolean;
}) {
  const tone = {
    assistant: "assistant",
    waiting: "warning",
    in_progress: "info",
    closed: "neutral",
  } as const;
  return (
    <StatusBadge tone={tone[status]} small={small}>
      {states[status]}
    </StatusBadge>
  );
}
