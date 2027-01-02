import type { ServerSummary } from "@/features/support/types/server-case";
import type { SummaryAction } from "@/features/support/types/support-action";
import { toSummary } from "@/features/support/utils/to-summary";
import { get, post } from "@/lib/http/client";

export async function getSummary(token: string, ticket: string) {
  const path = `support/cases/${ticket}/summary`;
  const found = await get<ServerSummary | null>(path, token);
  return found && toSummary(found);
}

export async function changeSummary(token: string, action: SummaryAction) {
  const path = `support/cases/${action.ticket}/summaries`;
  const changed = await post<ServerSummary>(
    action.type === "summarize"
      ? path
      : `${path}/${action.summary}/${action.type}`,
    token,
    action.type === "approve"
      ? {
          item_details: action.text.details,
          open_points: action.text.points,
          next_question: action.text.question,
        }
      : undefined,
  );
  return toSummary(changed);
}
