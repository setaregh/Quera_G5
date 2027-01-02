import type { ServerSummary } from "@/features/support/types/server-case";
import type { ChatSummary } from "@/features/support/types/summary";

const toVersion = (s: Omit<ServerSummary, "last_approved">): ChatSummary => ({
  id: s.id,
  status: s.status,
  stale: s.is_outdated,
  text: {
    details: s.item_details ?? "",
    points: s.open_points ?? "",
    question: s.next_question ?? "",
  },
  reviewer: s.reviewed_by?.full_name,
  reviewedAt: s.reviewed_at ?? undefined,
});

export const toSummary = (s: ServerSummary): ChatSummary => ({
  ...toVersion(s),
  lastApproved: s.last_approved ? toVersion(s.last_approved) : undefined,
});
