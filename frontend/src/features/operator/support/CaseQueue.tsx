import { useId, useRef, useState } from "react";
import { ChevronLeft, Search } from "lucide-react";
import { Options } from "../../../shared/components/Options";
import { CaseStatusBadge } from "../../cases/CaseStatusBadge";
import {
  Button,
  EmptyState,
  Field,
  FilterBar,
  Input,
  InlineAlert,
  Select,
} from "../../../design-system";
import { owns, types, type StaffCase } from "../../../shared/workflow";

const queues = [
  { value: "waiting", label: "منتظر کارشناس" },
  { value: "mine", label: "پرونده‌های من" },
  { value: "closed", label: "بسته‌شده" },
] as const;

type Queue = (typeof queues)[number]["value"];

type CaseQueueProps = {
  cases?: StaffCase[];
  userId: string;
  selected: string;
  returnTo: string;
  connected: boolean;
  readError: string;
  retry: () => void;
  openCase: (id: string) => void;
};

export function CaseQueue({
  cases,
  userId,
  selected,
  returnTo,
  connected,
  readError,
  retry,
  openCase,
}: CaseQueueProps) {
  const headingId = useId();
  const scopeId = useId();
  const searchInput = useRef<HTMLInputElement>(null);
  const [queue, setQueue] = useState<Queue>("waiting");
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const code = query.trim().toLowerCase();
  const rows = cases?.filter(
    (ticket) =>
      (code
        ? ticket.code.toLowerCase().includes(code)
        : queue === "mine"
          ? owns(ticket, userId)
          : ticket.status === queue) &&
      (!kind || ticket.kind === kind),
  );
  const loading = connected && !cases && !readError;
  const resultCount = rows && rows.length.toLocaleString("fa-IR");

  return (
    <section
      className="grid min-w-0 rounded-panel border border-line bg-surface max-queue:group-data-[detail=true]:hidden sticky-queue:sticky sticky-queue:top-4 sticky-queue:flex sticky-queue:max-h-[calc(100dvh-2rem)] sticky-queue:flex-col"
      aria-labelledby={headingId}
    >
      <div className="grid gap-3 p-4">
        <div className="flex flex-wrap items-baseline justify-between gap-x-2 gap-y-1">
          <h2 className="text-section font-bold" id={headingId}>
            صف پرونده‌ها
          </h2>
          <p role="status" className="text-sm text-muted">
            {loading
              ? "در حال دریافت…"
              : resultCount !== undefined
                ? `${resultCount} پرونده`
                : ""}
          </p>
        </div>
        <div
          className="flex flex-wrap gap-1"
          role="group"
          aria-label="صف پرونده"
        >
          {queues.map(({ value, label }) => (
            <Button
              key={value}
              variant="quiet"
              size="compact"
              aria-pressed={queue === value && !code}
              onClick={() => {
                setQueue(value);
                setQuery("");
              }}
            >
              {label}
            </Button>
          ))}
        </div>
        <FilterBar label="جست‌وجو در پرونده‌ها">
          <Field label="جست‌وجوی پرونده">
            <span className="relative grid items-center">
              <Search
                className="pointer-events-none absolute start-3 text-muted"
                size={16}
                aria-hidden="true"
              />
              <Input
                insetIcon
                ref={searchInput}
                type="search"
                dir="auto"
                placeholder="کد پیگیری"
                value={query}
                aria-describedby={code ? scopeId : undefined}
                onChange={(event) => setQuery(event.target.value)}
              />
            </span>
          </Field>
          {code && (
            <p className="text-sm text-muted" id={scopeId} role="status">
              جست‌وجو در همهٔ وضعیت‌ها
            </p>
          )}
          <Field label="نوع وسیله">
            <Select
              value={kind}
              onChange={(event) => setKind(event.target.value)}
            >
              <option value="">همهٔ وسایل</option>
              <Options />
            </Select>
          </Field>
        </FilterBar>
      </div>
      {!connected && (
        <div className="grid gap-3 p-4">
          <InlineAlert tone="warning">
            سرویس پرونده‌ها هنوز متصل نیست.
          </InlineAlert>
        </div>
      )}
      {readError && (
        <div className="grid gap-3 p-4">
          <InlineAlert>{readError}</InlineAlert>
          <Button variant="secondary" onClick={retry}>
            تلاش دوباره
          </Button>
        </div>
      )}
      {rows?.length === 0 && (
        <EmptyState
          title={
            cases?.length
              ? "پرونده‌ای پیدا نشد."
              : "هنوز پرونده‌ای ثبت نشده است."
          }
        >
          {(code || kind) && (
            <Button
              variant="quiet"
              onClick={() => {
                setQuery("");
                setKind("");
                searchInput.current?.focus();
              }}
            >
              پاک کردن فیلترها
            </Button>
          )}
        </EmptyState>
      )}
      {rows && rows.length > 0 && (
        <ul
          className="grid gap-1 border-t border-line p-2 sticky-queue:overflow-y-auto"
          role="list"
          aria-label="پرونده‌ها"
        >
          {rows.map((ticket) => (
            <li key={ticket.id}>
              <button
                type="button"
                className="group/row grid min-h-18 w-full cursor-pointer grid-cols-[minmax(0,1fr)_auto] items-center gap-x-2 gap-y-1 rounded-control border border-line border-s-3 border-s-transparent bg-surface px-3 py-2 text-start font-normal text-ink enabled:hover:bg-canvas disabled:cursor-not-allowed disabled:opacity-[.52] aria-pressed:border-s-primary aria-pressed:bg-primary-soft"
                aria-pressed={selected === ticket.id}
                data-queue-return-focus={
                  returnTo === ticket.id ? "" : undefined
                }
                onClick={() => openCase(ticket.id)}
              >
                <span className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
                  <strong className="group-aria-pressed/row:underline group-aria-pressed/row:underline-offset-4">
                    {types[ticket.kind]}
                  </strong>
                  <bdi className="text-sm text-muted tabular-nums">
                    {ticket.code}
                  </bdi>
                </span>
                <ChevronLeft
                  className="text-primary"
                  size={18}
                  aria-hidden="true"
                />
                <span className="col-span-full row-start-2 flex flex-wrap items-center gap-x-2 gap-y-1">
                  <CaseStatusBadge status={ticket.status} />
                  <span className="text-sm text-muted">
                    <span className="sr-only">مسئول پرونده: </span>
                    <bdi>{ticket.owner?.name ?? "بدون مسئول"}</bdi>
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
