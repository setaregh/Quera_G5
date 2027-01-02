import type { Ticket } from "@/features/cases/types/case";

const progress = (c: Ticket) =>
  c.messages.reduce(
    (total, m) => total + m.content.length + (m.status === "streaming" ? 0 : 1),
    0,
  );

export const isOlder = (next: Ticket, shown: Ticket) =>
  next.version < shown.version ||
  (next.version === shown.version && progress(next) < progress(shown));
