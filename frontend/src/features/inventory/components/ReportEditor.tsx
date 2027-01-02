import {
  LONGEST_PLACE,
  LONGEST_TEXT,
} from "@/features/inventory/constants/report";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, Lock, PackagePlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { Alert } from "@/components/ui/alert";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import type { Kind } from "@/features/cases/types/case";
import type { ReportFields } from "@/features/inventory/types/item-action";
import { KindPicker } from "@/features/cases/components/KindPicker";
import {
  clockOf,
  dayOf,
  daysToChoose,
  toInstant,
} from "@/features/inventory/utils/found-time";
import type { ItemReport, Vehicle } from "@/features/inventory/types/item";
import { VehicleLookup } from "./VehicleLookup";

export function ReportEditor({
  report,
  itemVersion = 0,
  saving,
  error,
  save,
  close,
}: {
  report?: ItemReport;
  itemVersion?: number;
  saving: boolean;
  error: string;
  save: (fields: ReportFields, itemVersion: number) => Promise<boolean>;
  close: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const [version] = useState(itemVersion);
  const outdated = !saving && itemVersion !== version;
  const before = report && new Date(report.found);
  const [vehicle, setVehicle] = useState<Vehicle | undefined>(report?.vehicle);
  const [kind, setKind] = useState<Kind>(report?.kind ?? "earbuds");
  const [description, describe] = useState(report?.description ?? "");
  const [place, setPlace] = useState(report?.place ?? "");
  const [mark, setMark] = useState(report?.mark ?? "");
  const [day, setDay] = useState(dayOf(before ?? new Date()));
  const [clock, setClock] = useState(before ? clockOf(before) : "");
  const [failed, fail] = useState(false);
  useEffect(() => heading.current?.focus(), []);

  const sameTime = before && dayOf(before) === day && clockOf(before) === clock;
  const found = sameTime ? report.found : clock && toInstant(day, clock);
  const inFuture = Boolean(found) && new Date(found) > new Date();
  const ready = Boolean(
    vehicle && found && !inFuture && description.trim() && place.trim(),
  );
  const title = report ? `ویرایش گزارش ${report.code}` : "ثبت وسیلهٔ پیداشده";

  async function submit() {
    if (!ready || !vehicle) return;
    fail(false);
    const fields = {
      vehicle: vehicle.id,
      kind,
      description,
      place,
      found,
      mark,
    };
    if (!(await save(fields, version))) fail(true);
  }

  return (
    <Card className="flex flex-col gap-4 p-5! panes:h-full panes:overflow-y-auto scrollbar-soft">
      <div className="flex items-center gap-3 border-b border-line pb-4">
        <Button
          variant="secondary"
          className="queue:hidden"
          aria-label="بازگشت به فهرست"
          onClick={close}
        >
          <ArrowRight size={18} aria-hidden="true" />
        </Button>
        <span className="grid size-9 flex-none place-items-center rounded-control bg-primary-soft text-primary max-queue:hidden">
          <PackagePlus size={16} aria-hidden="true" />
        </span>
        <div className="min-w-0 leading-normal">
          <h2 className="text-base font-bold" ref={heading} tabIndex={-1}>
            {title}
          </h2>
          <p className="text-sm text-muted">
            چیزی را که راننده پشت تلفن می‌گوید وارد کنید.
          </p>
        </div>
      </div>
      {outdated && (
        <Alert variant="warning">
          این وسیله در این فاصله تغییر کرده است. انصراف بدهید و ویرایش را با
          اطلاعات جدید دوباره شروع کنید.
        </Alert>
      )}
      <form
        className="grid max-w-3xl grid-cols-1 gap-5"
        aria-label={title}
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <VehicleLookup selected={vehicle} select={setVehicle} />
        <KindPicker kind={kind} choose={setKind} />
        <Field label="توضیحات راننده">
          <Textarea
            required
            rows={4}
            maxLength={LONGEST_TEXT}
            dir="auto"
            placeholder="رنگ، جنس، اندازه و هر چیزی که راننده می‌گوید"
            value={description}
            onChange={(event) => describe(event.target.value)}
          />
        </Field>
        <div className="grid items-start gap-4 @xl:grid-cols-3">
          <Field label="محل پیدا شدن">
            <Input
              required
              dir="auto"
              maxLength={LONGEST_PLACE}
              placeholder="مثلاً: زیر صندلی عقب"
              value={place}
              onChange={(event) => setPlace(event.target.value)}
            />
          </Field>
          <Field label="روز پیدا شدن">
            <NativeSelect
              value={day}
              onChange={(event) => setDay(event.target.value)}
            >
              {daysToChoose(new Date(), day).map(({ value, label }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </NativeSelect>
          </Field>
          <Field label="ساعت پیدا شدن">
            <Input
              required
              type="time"
              value={clock}
              onChange={(event) => setClock(event.target.value)}
            />
          </Field>
        </div>
        {inFuture && <Alert>زمان پیدا شدن نمی‌تواند در آینده باشد.</Alert>}
        <div className="grid gap-2 rounded-control bg-canvas p-4">
          <Field label="نشانهٔ خصوصی (اختیاری)">
            <Input
              dir="auto"
              maxLength={LONGEST_TEXT}
              placeholder="مثلاً: برچسب مثلث آبی داخل در"
              value={mark}
              onChange={(event) => setMark(event.target.value)}
            />
          </Field>
          <p className="flex items-start gap-1.5 text-sm text-muted">
            <Lock className="mt-1 flex-none" size={14} aria-hidden="true" />
            فقط کارشناس‌ها این را می‌بینند. برای مطمئن شدن از صاحب وسیله است.
          </p>
        </div>
        {failed && error && <Alert>{error}</Alert>}
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={!ready || outdated}>
            {report ? "ذخیرهٔ تغییرات" : "ذخیرهٔ گزارش"}
          </Button>
          <Button variant="soft" onClick={close}>
            انصراف
          </Button>
        </div>
      </form>
    </Card>
  );
}
