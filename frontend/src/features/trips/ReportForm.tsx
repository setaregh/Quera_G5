import { useEffect, useRef } from "react";
import { ArrowRight, PackageSearch } from "lucide-react";
import { Button, Card, Field, TextArea } from "../../design-system";
import type { Trip } from "../../shared/api";
import type { Kind, Run } from "../../shared/workflow";
import { KindPicker } from "../cases/KindPicker";
import { useDraft } from "../cases/useDraft";
import { useMessageForm } from "../cases/useMessageForm";
import { TripRoute } from "./TripRoute";
import { TripTime } from "./TripTime";

const label = "ثبت گزارش و شروع گفتگو";

export function ReportForm({
  trip,
  userId,
  disabled,
  run,
  close,
  onSaved,
}: {
  trip: Trip;
  userId: string;
  disabled: boolean;
  run: Run;
  close: () => void;
  onSaved: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const scope = userId + ":report";
  const [savedKind, saveKind] = useDraft(scope + ":kind");
  const kind = (savedKind || "earbuds") as Kind;
  const { value, sending, result, blocked, send, change, sendOnEnter } =
    useMessageForm({
      scope,
      disabled,
      submit: async (text) => {
        const saved = await run({ type: "open", trip: trip.id, kind, text });
        if (saved) {
          saveKind("");
          onSaved();
        }
        return saved;
      },
    });
  useEffect(() => heading.current?.focus(), []);

  return (
    <Card className="flex flex-col gap-4 p-5! panes:h-full panes:overflow-y-auto scrollbar-soft">
      <div className="flex items-center gap-3 border-b border-line pb-4">
        <Button
          variant="quiet"
          className="queue:hidden"
          aria-label="بازگشت به فهرست"
          onClick={close}
        >
          <ArrowRight size={18} aria-hidden="true" />
        </Button>
        <span className="grid size-9 flex-none place-items-center rounded-control bg-primary-soft text-primary max-queue:hidden">
          <PackageSearch size={16} aria-hidden="true" />
        </span>
        <div className="min-w-0 leading-normal">
          <h2 className="text-base font-bold" ref={heading} tabIndex={-1}>
            گزارش وسیلهٔ جامانده
          </h2>
          <p className="flex flex-wrap items-center gap-x-2 text-sm text-muted">
            <TripRoute trip={trip} />
            <TripTime trip={trip} />
          </p>
        </div>
      </div>
      <form
        className="grid grid-cols-1 gap-4"
        aria-label={label}
        onSubmit={(event) => {
          event.preventDefault();
          void send();
        }}
      >
        <KindPicker kind={kind} choose={saveKind} />
        <Field label="چه شکلی است و کجا جا مانده؟">
          <TextArea
            rows={4}
            maxLength={4000}
            dir="auto"
            placeholder="مثلاً: کیس مشکی با بند طوسی، صندلی عقب سمت راست"
            value={value}
            disabled={sending}
            onChange={(event) => change(event.target.value)}
            onKeyDown={sendOnEnter}
          />
        </Field>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <small
            role="status"
            className={`text-sm ${result ? "text-error-text" : "text-muted"}`}
          >
            {sending
              ? "در حال ثبت…"
              : result || "بعد از ثبت، کد پیگیری می‌گیرید."}
          </small>
          <Button type="submit" className="max-queue:w-full" disabled={blocked}>
            {label}
          </Button>
        </div>
      </form>
    </Card>
  );
}
