import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Field } from "@/components/ui/field";
import { Alert } from "@/components/ui/alert";
import { Textarea } from "@/components/ui/textarea";
import { formatTime } from "@/lib/format-time";
import type { RunInventoryAction } from "@/features/inventory/types/item-action";
import type { Match } from "@/features/inventory/types/item";

export function ReserveDialog({
  match,
  item,
  codes,
  run,
  error,
  onClose,
}: {
  match: Match;
  item: string;
  codes: string;
  run: RunInventoryAction;
  error: string;
  onClose: () => void;
}) {
  const reasonBox = useRef<HTMLTextAreaElement>(null);
  const [reason, explain] = useState("");
  const [seen, see] = useState(match.last);
  const newer = match.last.id !== seen.id;
  return (
    <ConfirmDialog
      title={`رزرو ${codes} برای پروندهٔ ${match.code}`}
      confirmLabel="رزرو شود"
      error={error}
      disabled={!reason.trim() || newer}
      firstField={reasonBox}
      onConfirm={() =>
        run({
          type: "reserve",
          ticket: match.id,
          item,
          reason,
          seen: seen.id,
        })
      }
      onClose={onClose}
    >
      <figure className="grid gap-1 text-sm">
        <figcaption className="flex flex-wrap justify-between gap-2 text-muted">
          <span>
            آخرین پیام <bdi>{match.passenger}</bdi>
          </span>
          <time dateTime={match.last.at}>{formatTime(match.last.at)}</time>
        </figcaption>
        <blockquote
          className="max-h-40 overflow-y-auto rounded-control bg-canvas px-3 py-2 wrap-anywhere whitespace-pre-wrap scrollbar-soft"
          dir="auto"
        >
          {match.last.text}
        </blockquote>
      </figure>
      {newer && (
        <div className="grid justify-items-start gap-2">
          <Alert variant="warning">
            مسافر همین حالا پیام جدیدی فرستاد. اول آن را بخوانید.
          </Alert>
          <Button variant="outline" size="sm" onClick={() => see(match.last)}>
            پیام جدید را خواندم
          </Button>
        </div>
      )}
      <Field label="دلیل رزرو">
        <Textarea
          ref={reasonBox}
          dir="auto"
          rows={3}
          maxLength={2000}
          placeholder="چرا فکر می‌کنید این وسیله مال این مسافر است؟"
          value={reason}
          onChange={(event) => explain(event.target.value)}
        />
      </Field>
      <p className="text-sm text-muted">
        تا وقتی رزرو لغو نشود، این وسیله برای پروندهٔ دیگری رزرو نمی‌شود.
      </p>
    </ConfirmDialog>
  );
}
