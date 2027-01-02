import { useEffect, useRef, useState } from "react";
import {
  ConfirmDialog,
  Field,
  InlineAlert,
  Input,
  Spinner,
} from "../../../design-system";
import { errorText } from "../../../shared/api";
import { time, types, type Run } from "../../../shared/workflow";
import { firstItemView, listItems } from "./inventory-api";
import { codesOf, vehicleName, type FoundItem } from "./item";
import { ItemStatusBadge } from "./ItemStatusBadge";

const LONGEST_CODE = 20;
const TYPING_PAUSE = 300;

export function MergeDialog({
  item,
  token,
  run,
  error,
  onClose,
}: {
  item: FoundItem;
  token: string;
  run: Run;
  error: string;
  onClose: () => void;
}) {
  const codeBox = useRef<HTMLInputElement>(null);
  const [code, type] = useState("");
  const [search, setSearch] = useState<{
    code: string;
    item?: FoundItem;
    problem?: string;
  }>();
  const typed = code.trim();
  useEffect(() => {
    if (!typed) return;
    let stale = false;
    const timer = setTimeout(async () => {
      const result = await listItems(token, { ...firstItemView, code: typed })
        .then(({ items }) => ({ item: items.at(0) }))
        .catch((e: unknown) => ({ problem: errorText(e) }));
      if (!stale) setSearch({ code: typed, ...result });
    }, TYPING_PAUSE);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [typed, token]);

  const result = typed && search?.code === typed ? search : undefined;
  const other = result?.item;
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
      {typed && !result && <Spinner label="در حال جست‌وجو" />}
      {result?.problem && <InlineAlert>{result.problem}</InlineAlert>}
      {result && !result.problem && !other && (
        <InlineAlert tone="warning">وسیله‌ای با این کد پیدا نشد.</InlineAlert>
      )}
      {same && (
        <InlineAlert tone="warning">
          این کد از قبل برای همین وسیله ثبت شده است.
        </InlineAlert>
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
                  <bdi>{report.code}</bdi> · {types[report.kind]}
                </span>
                <ItemStatusBadge small status={other.status} />
              </span>
              <span className="wrap-anywhere" dir="auto">
                {report.description}
              </span>
              <span className="text-muted">
                {vehicleName(report.vehicle)} ·{" "}
                <bdi>{report.vehicle.plate}</bdi> ·{" "}
                <time dateTime={report.found}>{time(report.found)}</time>
              </span>
            </li>
          ))}
        </ul>
      )}
    </ConfirmDialog>
  );
}
