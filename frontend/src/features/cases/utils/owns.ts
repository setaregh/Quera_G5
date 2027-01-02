import type { Ticket } from "@/features/cases/types/case";

export const owns = (
  { status, owner }: Pick<Ticket, "status" | "owner">,
  userId: string,
) => status === "in_progress" && owner?.id === userId;
