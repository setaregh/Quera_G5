import { useRef, useState } from "react";
import { Bookmark, BookmarkX, PackageCheck } from "lucide-react";
import { Button, ConfirmDialog, Field, TextArea } from "../../../design-system";
import { time, type Run } from "../../../shared/workflow";
import type { ItemReservation } from "./item";

export function ReservationDetails({
  reservation,
  userId,
  run,
  error,
  openCase,
}: {
  reservation: ItemReservation;
  userId: string;
  run: Run;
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
          <time dateTime={reservation.at}>{time(reservation.at)}</time>
        </p>
        {reservation.endedAt && (
          <p>
            تحویل: <bdi>{reservation.endedBy}</bdi> ·{" "}
            <time dateTime={reservation.endedAt}>
              {time(reservation.endedAt)}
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
            variant="danger-outline"
            aria-haspopup="dialog"
            onClick={() => show("cancel")}
          >
            <BookmarkX size={16} aria-hidden="true" />
            لغو رزرو
          </Button>
        </div>
      )}
      <Button variant="secondary" onClick={() => openCase(ticket)}>
        مشاهدهٔ پرونده
      </Button>
      {open === "deliver" && (
        <ConfirmDialog
          title={`تحویل وسیله به پروندهٔ ${code}`}
          confirmLabel="تحویل شد"
          error={error}
          disabled={false}
          firstField={reasonBox}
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
          danger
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
            <TextArea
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
