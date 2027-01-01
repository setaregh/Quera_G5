import { useState } from "react";
import { Sparkles } from "lucide-react";
import { Button, Dialog, InlineAlert } from "../../../design-system";
import type { Run, StaffCase } from "../../../shared/workflow";
import { SummaryEditor, type SummaryDraft } from "./SummaryEditor";

export function CaseSummary({
  c,
  run,
  error,
}: {
  c: StaffCase;
  run: Run;
  error: string;
}) {
  const [open, show] = useState(false);
  const [draft, change] = useState<SummaryDraft>();
  function openWindow() {
    show(true);
    if (c.summary === null && c.status !== "closed")
      void run({ type: "summarize", ticket: c.id, version: c.version });
  }
  return (
    <>
      <Button size="compact" aria-haspopup="dialog" onClick={openWindow}>
        <Sparkles size={16} aria-hidden="true" />
        خلاصهٔ گفتگو
        {c.summary?.stale && (
          <span className="size-2 rounded-full bg-warning-bg">
            <span className="sr-only">قدیمی</span>
          </span>
        )}
      </Button>
      {open && (
        <Dialog wide title="خلاصهٔ گفتگو" onClose={() => show(false)}>
          {() => (
            <>
              {error && <InlineAlert>{error}</InlineAlert>}
              <SummaryEditor c={c} run={run} draft={draft} change={change} />
            </>
          )}
        </Dialog>
      )}
    </>
  );
}
