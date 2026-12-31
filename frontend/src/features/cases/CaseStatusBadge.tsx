import { StatusBadge } from "../../design-system";
import { states, type Ticket } from "../../shared/workflow";

export function CaseStatusBadge({ status }: { status: Ticket["status"] }) {
  const tone = {
    assistant: "info",
    waiting: "warning",
    in_progress: "info",
    closed: "neutral",
  } as const;
  return <StatusBadge tone={tone[status]}>{states[status]}</StatusBadge>;
}
