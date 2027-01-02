import { useState } from "react";
import { Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { RetryAlert } from "@/components/RetryAlert";
import { Modal } from "@/components/Modal";
import { Alert } from "@/components/ui/alert";
import type { RunSupportAction } from "@/features/support/types/support-action";
import type { StaffCase } from "@/features/support/types/staff-case";
import { SummaryEditor } from "./SummaryEditor";
import type { SummaryDraft } from "@/features/support/types/summary";

export function CaseSummary({
  c,
  run,
  error,
  readError,
  retry,
}: {
  c: StaffCase;
  run: RunSupportAction;
  error: string;
  readError: string;
  retry: () => void;
}) {
  const [open, show] = useState(false);
  const [draft, change] = useState<SummaryDraft>();
  function openWindow() {
    show(true);
    if (c.summary === null && c.status !== "closed")
      void run({ type: "summarize", ticket: c.id });
  }
  return (
    <>
      <Button size="sm" aria-haspopup="dialog" onClick={openWindow}>
        <Sparkles size={16} aria-hidden="true" />
        خلاصهٔ گفتگو
        {c.summary?.stale && (
          <span className="size-2 rounded-full bg-warning-bg">
            <span className="sr-only">قدیمی</span>
          </span>
        )}
      </Button>
      {open && (
        <Modal wide title="خلاصهٔ گفتگو" onClose={() => show(false)}>
          {error && <Alert>{error}</Alert>}
          {readError && <RetryAlert error={readError} retry={retry} />}
          {(c.summary !== undefined || !readError) && (
            <SummaryEditor c={c} run={run} draft={draft} change={change} />
          )}
        </Modal>
      )}
    </>
  );
}
