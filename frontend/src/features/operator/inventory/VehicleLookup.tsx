import { useEffect, useId, useState } from "react";
import { Car, Check } from "lucide-react";
import { Button, Field, Input } from "../../../design-system";
import { HttpError, errorText, request } from "../../../shared/api";
import { vehicleName, type Vehicle } from "./item";

export type Lookup = { token: string; expire: () => void };

export function VehicleLookup({
  lookup,
  selected,
  select,
}: {
  lookup: Lookup;
  selected?: Vehicle;
  select: (vehicle?: Vehicle) => void;
}) {
  const listId = useId();
  const [query, setQuery] = useState(selected?.plate ?? "");
  const [results, setResults] = useState<Vehicle[]>([]);
  const [status, setStatus] = useState("");
  const [active, setActive] = useState(-1);
  const [retry, setRetry] = useState(0);
  const [failed, setFailed] = useState(false);
  const ready = (query.match(/[\p{L}\p{N}]/gu)?.length ?? 0) >= 3;
  const { token, expire } = lookup;
  useEffect(() => {
    if (!ready || selected) return;
    let stale = false;
    setStatus("در حال جست‌وجوی پلاک…");
    const timer = setTimeout(async () => {
      try {
        const { vehicles } = await request<{ vehicles: Vehicle[] }>(
          "vehicles?" + new URLSearchParams({ query }),
          token,
        );
        if (stale) return;
        setResults(vehicles);
        setStatus(
          vehicles.length
            ? "خودرو را از فهرست انتخاب کنید."
            : "خودرویی پیدا نشد.",
        );
      } catch (error) {
        if (stale) return;
        if (error instanceof HttpError && error.status === 401) {
          expire();
          return;
        }
        setFailed(true);
        setStatus(errorText(error));
      }
    }, 300);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [query, ready, selected, token, expire, retry]);

  function choose(vehicle: Vehicle) {
    select(vehicle);
    setQuery(vehicle.plate);
    setResults([]);
    setActive(-1);
    setStatus("");
  }
  return (
    <div className="relative">
      <Field label="ماشین و پلاک">
        <Input
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={results.length > 0}
          aria-controls={listId}
          aria-activedescendant={
            active >= 0 ? listId + "-" + active : undefined
          }
          autoComplete="off"
          required
          dir="auto"
          maxLength={128}
          value={query}
          placeholder="حداقل سه حرف یا رقم پلاک"
          onChange={(e) => {
            select(undefined);
            setQuery(e.target.value);
            setResults([]);
            setStatus("");
            setActive(-1);
            setFailed(false);
          }}
          onKeyDown={(e) => {
            if (!results.length) return;
            if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              setActive(
                e.key === "ArrowDown"
                  ? (active + 1) % results.length
                  : active <= 0
                    ? results.length - 1
                    : active - 1,
              );
            } else if (e.key === "Enter") {
              e.preventDefault();
              if (active >= 0) choose(results[active]);
            } else if (e.key === "Escape") {
              setResults([]);
              setActive(-1);
              setStatus("");
            }
          }}
        />
      </Field>
      <p role="status" className="mt-1 text-sm">
        {selected ? (
          <span className="flex items-center gap-1.5 font-medium text-success-text">
            <Check size={16} aria-hidden="true" />
            {vehicleName(selected)} انتخاب شد
          </span>
        ) : (
          <span className={failed ? "text-error-text" : "text-muted"}>
            {status}
          </span>
        )}
      </p>
      {failed && (
        <Button
          variant="soft"
          size="compact"
          onClick={() => {
            setFailed(false);
            setRetry((n) => n + 1);
          }}
        >
          تلاش دوباره
        </Button>
      )}
      <ul
        id={listId}
        role="listbox"
        aria-label="خودروهای پیدا شده"
        className="absolute inset-x-0 top-[4.25rem] z-10 grid max-h-64 gap-1 overflow-y-auto rounded-control border border-line bg-surface p-1.5 shadow-lg scrollbar-soft [&[hidden]]:hidden"
        hidden={!results.length}
      >
        {results.map((v, i) => (
          <li
            key={v.id}
            role="option"
            id={listId + "-" + i}
            aria-selected={active === i}
            className="flex cursor-pointer items-center gap-2 rounded-lg p-2 text-sm hover:bg-canvas aria-selected:bg-primary-soft"
            onClick={() => choose(v)}
          >
            <Car
              className="flex-none text-muted"
              size={16}
              aria-hidden="true"
            />
            <span className="min-w-0 flex-1">{vehicleName(v)}</span>
            <bdi className="text-muted">{v.plate}</bdi>
          </li>
        ))}
      </ul>
    </div>
  );
}
