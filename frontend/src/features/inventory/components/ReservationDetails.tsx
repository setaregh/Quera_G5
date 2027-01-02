import { useRef, useState } from "react";
import { Bookmark, BookmarkX, PackageCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/textarea";
import { formatTime } from "@/lib/format-time";
import type { RunInventoryAction } from "@/features/inventory/types/item-action";
import type { ItemReservation } from "@/features/inventory/types/item";

export function ReservationDetails({
  reservation,
  userId,
  run,
  error,
  openCase,
}: {
  reservation: ItemReservation;
  userId: string;
  run: RunInventoryAction;
  error: string;
  openCase: (id: string) => void;
}) {
  const [open, show] = useState<"deliver" | "cancel">();
  const [reason, explain] = useState("");
  const reasonBox = useRef<HTMLTextAreaElement>(null);
  const { id, ticket, code, owner } = reservation;
  const active = reservation.status === "active";
  const mine = owner?.id === userId;
  const hide = () => show(undefined);
  return (
    <section className="grid gap-3" aria-label="رزرو">
      <h3 className="flex items-center gap-2 font-medium">
        <Bookmark className="text-primary" size={18} aria-hidden="true" />
        {active ? "رزروشده برای" : "تحویل‌شده به"} <bdi>{code}</bdi>
      </h3>
      <div className="grid gap-1 text-sm text-muted">
        <p
          className="rounded-control bg-canvas px-3 py-2 text-ink wrap-anywhere whitespace-pre-wrap"
          dir="auto"
        >
          {reservation.reason}
        </p>
        <p>
          رزرو: <bdi>{reservation.by}</bdi> ·{" "}
          <time dateTime={reservation.at}>{formatTime(reservation.at)}</time>
        </p>
        {reservation.endedAt && (
          <p>
            تحویل: <bdi>{reservation.endedBy}</bdi> ·{" "}
            <time dateTime={reservation.endedAt}>
              {formatTime(reservation.endedAt)}
            </time>
          </p>
        )}
        {active && owner && !mine && (
          <p>
            فقط <bdi>{owner.name}</bdi>، مسئول پرونده، می‌تواند تحویل یا لغو را
            ثبت کند.
          </p>
        )}
      </div>
      {active && mine && (
        <div className="grid grid-cols-2 gap-2">
          <Button aria-haspopup="dialog" onClick={() => show("deliver")}>
            <PackageCheck size={16} aria-hidden="true" />
            ثبت تحویل
          </Button>
          <Button
            variant="destructive-outline"
            aria-haspopup="dialog"
            onClick={() => show("cancel")}
          >
            <BookmarkX size={16} aria-hidden="true" />
            لغو رزرو
          </Button>
        </div>
      )}
      <Button variant="outline" onClick={() => openCase(ticket)}>
        مشاهدهٔ پرونده
      </Button>
      {open === "deliver" && (
        <ConfirmDialog
          title={`تحویل وسیله به پروندهٔ ${code}`}
          confirmLabel="تحویل شد"
          error={error}
          onConfirm={() => run({ type: "deliver", ticket, reservation: id })}
          onClose={hide}
        >
          <p className="text-sm text-muted">
            وقتی ثبت کنید که وسیله به دست مسافر رسیده است. وسیله تحویل‌شده و
            پرونده بسته می‌شود، و مسافر باخبر می‌شود. این کار برگشت ندارد.
          </p>
        </ConfirmDialog>
      )}
      {open === "cancel" && (
        <ConfirmDialog
          destructive
          title={`لغو رزرو پروندهٔ ${code}`}
          confirmLabel="رزرو لغو شود"
          error={error}
          disabled={!reason.trim()}
          firstField={reasonBox}
          onConfirm={() =>
            run({ type: "cancel", ticket, reservation: id, reason })
          }
          onClose={hide}
        >
          <Field label="دلیل لغو">
            <Textarea
              ref={reasonBox}
              dir="auto"
              rows={3}
              maxLength={2000}
              value={reason}
              onChange={(event) => explain(event.target.value)}
            />
          </Field>
          <p className="text-sm text-muted">
            وسیله دوباره آزاد می‌شود و پرونده باز می‌ماند. مسافر از لغو باخبر
            می‌شود، ولی دلیل را نمی‌بیند.
          </p>
        </ConfirmDialog>
      )}
    </section>
  );
}
