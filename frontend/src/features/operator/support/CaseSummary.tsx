import { useState } from "react";
import { Sparkles } from "lucide-react";
import { Button, Dialog, InlineAlert } from "../../../design-system";
import type { Run, StaffCase } from "../../../shared/workflow";
import { SummaryEditor, type SummaryDraft } from "./SummaryEditor";

export function CaseSummary({
  c,
  run,
  missing = false,
  error,
}: {
  c: StaffCase;
  run: Run;
  missing?: boolean;
  error: string;
}) {
  const ref = { ticket: c.id, version: c.version };
  const s = c.summary;
  const [open, show] = useState(false);
  const [draft, change] = useState<SummaryDraft>();
  return (
    <>
      <Button size="compact" aria-haspopup="dialog" onClick={() => show(true)}>
        <Sparkles size={16} aria-hidden="true" />
        خلاصهٔ گفتگو
      </Button>
      {open && (
        <Dialog wide title="خلاصهٔ گفتگو" onClose={() => show(false)}>
          {() => (
            <>
              {error && <InlineAlert>{error}</InlineAlert>}
              <Button
                variant="soft"
                disabled={s?.status === "generating" || missing}
                onClick={() => run({ ...ref, type: "summarize" })}
              >
                {s?.status === "generating" ? "در حال تهیه…" : "تهیهٔ خلاصه"}
              </Button>
              {missing && (
                <InlineAlert tone="warning">
                  خلاصهٔ گفتگو هنوز به سرور متصل نیست.
                </InlineAlert>
              )}
              {!s && !missing && (
                <p className="text-sm text-muted">
                  هنوز خلاصه‌ای تهیه نشده است.
                </p>
              )}
              <p
                role="status"
                className={s?.status === "failed" ? undefined : "sr-only"}
              >
                {s?.status === "failed"
                  ? "تهیهٔ خلاصه ممکن نشد. از متن چت استفاده کنید."
                  : s?.status === "generating"
                    ? "در حال تهیهٔ خلاصه…"
                    : ""}
              </p>
              {s && (
                <SummaryEditor
                  c={c}
                  summary={s}
                  run={run}
                  draft={draft}
                  change={change}
                />
              )}
            </>
          )}
        </Dialog>
      )}
    </>
  );
}
