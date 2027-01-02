import { useRef, useState } from "react";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { RetryAlert } from "@/components/RetryAlert";
import { Alert } from "@/components/ui/alert";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import { kindNames } from "@/features/cases/constants/kinds";
import { LONGEST_CODE } from "@/features/inventory/constants/item-list";
import { useItemSearch } from "@/features/inventory/hooks/useItemSearch";
import type { FoundItem } from "@/features/inventory/types/item";
import type { RunInventoryAction } from "@/features/inventory/types/item-action";
import { codesOf, vehicleName } from "@/features/inventory/utils/item-names";
import { formatTime } from "@/lib/format-time";
import { ItemStatusBadge } from "./ItemStatusBadge";

export function MergeDialog({
  item,
  run,
  error,
  onClose,
}: {
  item: FoundItem;
  run: RunInventoryAction;
  error: string;
  onClose: () => void;
}) {
  const codeBox = useRef<HTMLInputElement>(null);
  const [code, type] = useState("");
  const {
    searching,
    problem,
    retry,
    notFound,
    found: other,
  } = useItemSearch(code.trim());
  const same = other?.id === item.id;
  return (
    <ConfirmDialog
      title={`ادغام ${codesOf(item)} با گزارش دیگر`}
      confirmLabel="ادغام شوند"
      error={error}
      disabled={!other || same}
      firstField={codeBox}
      onConfirm={async () =>
        other ? run({ type: "merge", item: item.id, other: other.id }) : false
      }
      onClose={onClose}
    >
      <p className="text-sm text-muted">
        وقتی دو گزارش دربارهٔ یک وسیله‌اند، آن‌ها را یکی کنید. بعد از ادغام، هر
        دو کد به همین وسیله و یک وضعیت مشترک می‌رسند. ادغام برگشت ندارد.
      </p>
      <Field label="کد گزارش دوم">
        <Input
          ref={codeBox}
          dir="auto"
          autoComplete="off"
          maxLength={LONGEST_CODE}
          placeholder="مثلاً: F-82"
          value={code}
          onChange={(event) => type(event.target.value)}
        />
      </Field>
      {searching && <Spinner label="در حال جست‌وجو" />}
      {problem && <RetryAlert error={problem} retry={retry} />}
      {notFound && (
        <Alert variant="warning">وسیله‌ای با این کد پیدا نشد.</Alert>
      )}
      {same && (
        <Alert variant="warning">
          این کد از قبل برای همین وسیله ثبت شده است.
        </Alert>
      )}
      {other && !same && (
        <ul className="grid gap-2" role="list" aria-label="وسیلهٔ دوم">
          {other.reports.map((report) => (
            <li
              key={report.id}
              className="grid gap-1 rounded-control bg-canvas px-3 py-2 text-sm"
            >
              <span className="flex items-center justify-between gap-2 font-medium">
                <span>
                  <bdi>{report.code}</bdi> · {kindNames[report.kind]}
                </span>
                <ItemStatusBadge size="sm" status={other.status} />
              </span>
              <span className="wrap-anywhere" dir="auto">
                {report.description}
              </span>
              <span className="text-muted">
                {vehicleName(report.vehicle)} ·{" "}
                <bdi>{report.vehicle.plate}</bdi> ·{" "}
                <time dateTime={report.found}>{formatTime(report.found)}</time>
              </span>
            </li>
          ))}
        </ul>
      )}
    </ConfirmDialog>
  );
}
