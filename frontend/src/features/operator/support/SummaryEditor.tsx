import { useId } from "react";
import { Button, Field, TextArea } from "../../../design-system";
import type { Run, StaffCase } from "../../../shared/workflow";

type Summary = NonNullable<StaffCase["summary"]>;
export type SummaryDraft = { summary: string; text: string };

function describe({ stale, status }: Summary) {
  if (stale) return "قدیمی · پیام جدید را بررسی کنید";
  return status === "approved" ? "تأیید شده" : "پیش‌نویس";
}

export function SummaryEditor({
  c,
  summary,
  run,
  draft,
  change,
}: {
  c: StaffCase;
  summary: Summary;
  run: Run;
  draft?: SummaryDraft;
  change: (draft?: SummaryDraft) => void;
}) {
  const statusId = useId();
  if (!draft && !["draft", "approved"].includes(summary.status)) return null;

  const text = draft?.text ?? summary.text;
  const isOutdated = draft !== undefined && draft.summary !== summary.id;
  const decide = async (type: "approve" | "reject", decided: string) => {
    const saved = await run({
      ticket: c.id,
      version: c.version,
      type,
      summary: summary.id,
      text: decided,
    });
    if (saved) change(undefined);
  };

  return (
    <>
      <p role="status" id={statusId}>
        {describe(summary)}
      </p>
      <Field label="متن خلاصه">
        <TextArea
          dir="auto"
          aria-describedby={statusId}
          value={text}
          readOnly={summary.status === "approved"}
          onChange={(e) =>
            change({ summary: summary.id, text: e.target.value })
          }
        />
      </Field>
      {isOutdated && (
        <Button onClick={() => change(undefined)}>مشاهدهٔ نسخهٔ جدید</Button>
      )}
      {summary.status === "draft" && (
        <div className="flex flex-wrap items-center gap-3">
          <Button
            disabled={summary.stale || !text.trim() || isOutdated}
            onClick={() => decide("approve", text)}
          >
            تأیید
          </Button>
          <Button variant="soft" onClick={() => decide("reject", "")}>
            رد
          </Button>
          {draft && <Button onClick={() => change(undefined)}>بازنشانی</Button>}
        </div>
      )}
    </>
  );
}
