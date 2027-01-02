import { Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/EmptyState";
import { Alert } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";
import { Badge } from "@/components/ui/badge";
import { formatTime } from "@/lib/format-time";
import type {
  ChatSummary,
  SummaryDraft,
} from "@/features/support/types/summary";
import type { RunSupportAction } from "@/features/support/types/support-action";
import type { StaffCase } from "@/features/support/types/staff-case";
import { SummaryFields } from "./SummaryFields";

function SummaryState({ summary: s }: { summary: ChatSummary }) {
  if (s.status === "generating")
    return (
      <p role="status" className="flex items-center gap-2 text-sm text-muted">
        <Spinner />
        در حال تهیهٔ خلاصه…
      </p>
    );
  if (s.status === "failed")
    return (
      <Alert variant="warning">
        تهیهٔ خلاصه ممکن نشد. پیگیری را از روی گفتگو ادامه دهید.
      </Alert>
    );
  return (
    <>
      <div role="status" className="flex flex-wrap items-center gap-2">
        {s.status === "draft" && <Badge variant="info">پیش‌نویس</Badge>}
        {s.status === "approved" && <Badge variant="success">تأیید شده</Badge>}
        {s.status === "rejected" && <Badge variant="neutral">رد شده</Badge>}
        {s.stale && <Badge variant="warning">قدیمی</Badge>}
        {s.reviewer && s.reviewedAt && (
          <small className="text-muted">
            <bdi>{s.reviewer}</bdi> ·{" "}
            <time dateTime={s.reviewedAt}>{formatTime(s.reviewedAt)}</time>
          </small>
        )}
      </div>
      {s.stale && s.status !== "rejected" && (
        <Alert variant="warning">
          مسافر بعد از این خلاصه پیام جدیدی فرستاده است.
        </Alert>
      )}
    </>
  );
}

export function SummaryEditor({
  c,
  run,
  draft,
  change,
}: {
  c: StaffCase;
  run: RunSupportAction;
  draft?: SummaryDraft;
  change: (draft?: SummaryDraft) => void;
}) {
  const s = c.summary;
  if (s === undefined)
    return (
      <p role="status" className="flex justify-center py-6">
        <Spinner size={20} label="در حال دریافت خلاصه" />
      </p>
    );

  const ref = { ticket: c.id };
  const closed = c.status === "closed";
  const generating = s?.status === "generating";
  const reviewable = s?.status === "draft" && !closed;
  const keptDraft =
    draft && (draft.summary !== s?.id || s.status !== "draft")
      ? draft
      : undefined;
  const text = draft?.text ?? s?.text;
  const readable = s?.status === "draft" || s?.status === "approved";
  const needsNew = !readable || s.stale;

  const decide = async (type: "approve" | "reject") => {
    if (!s || !text) return;
    const decision = { ...ref, summary: s.id };
    const saved = await run(
      type === "approve" ? { ...decision, type, text } : { ...decision, type },
    );
    if (saved) change(undefined);
  };

  return (
    <>
      {s ? (
        <SummaryState summary={s} />
      ) : (
        <EmptyState Icon={Sparkles} title="هنوز خلاصه‌ای تهیه نشده است.">
          <p>مشخصات وسیله، نکات مبهم و یک سؤال پیشنهادی را از گفتگو بگیرید.</p>
        </EmptyState>
      )}
      {keptDraft && !generating && (
        <div className="grid justify-items-start gap-2 rounded-control bg-info-bg p-3 text-sm text-info-text">
          <p>خلاصه تغییر کرده است. متن ویرایش‌شدهٔ شما محفوظ است.</p>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => change(undefined)}
            >
              مشاهدهٔ خلاصهٔ جدید
            </Button>
            {s && reviewable && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => change({ ...keptDraft, summary: s.id })}
              >
                ادامه با متن من
              </Button>
            )}
          </div>
        </div>
      )}
      {text && (draft || readable) && (
        <SummaryFields
          text={text}
          change={
            s && reviewable && !keptDraft
              ? (next) => change({ summary: s.id, text: next })
              : undefined
          }
        />
      )}
      {s?.lastApproved && !readable && !draft && (
        <section
          className="grid gap-3 border-t border-line pt-4"
          aria-label="آخرین خلاصهٔ تأییدشده"
        >
          <h3 className="text-sm font-bold">آخرین خلاصهٔ تأییدشده</h3>
          <SummaryState summary={s.lastApproved} />
          <SummaryFields text={s.lastApproved.text} />
        </section>
      )}
      {!closed && !generating && (
        <div className="flex flex-wrap items-center gap-2">
          {reviewable && !keptDraft && (
            <>
              <Button
                disabled={s.stale || !text?.details.trim()}
                onClick={() => decide("approve")}
              >
                تأیید
              </Button>
              <Button
                variant="destructive-outline"
                onClick={() => decide("reject")}
              >
                رد
              </Button>
            </>
          )}
          <Button
            variant={needsNew ? "default" : "outline"}
            className={needsNew ? "" : "ms-auto"}
            onClick={() => run({ ...ref, type: "summarize" })}
          >
            <Sparkles size={16} aria-hidden="true" />
            {s ? "تهیهٔ خلاصهٔ جدید" : "تهیهٔ خلاصه"}
          </Button>
        </div>
      )}
    </>
  );
}
