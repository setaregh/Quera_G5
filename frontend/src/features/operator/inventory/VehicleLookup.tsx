import { useEffect, useId, useState } from "react";
import { Field, Input, Button } from "../../../design-system";
import { HttpError, errorText, request } from "../../../shared/api";

export type Vehicle = {
  id: string;
  plate: string;
  model: string;
  color: string;
};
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
  const [query, setQuery] = useState("");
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
    setStatus(vehicle.model + " · " + vehicle.color);
  }
  return (
    <div>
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
      <small role="status">{status}</small>
      {failed && (
        <Button
          variant="soft"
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
        hidden={!results.length}
      >
        {results.map((v, i) => (
          <li
            key={v.id}
            role="option"
            id={listId + "-" + i}
            aria-selected={active === i}
            className="cursor-pointer rounded-lg p-2 hover:bg-canvas aria-selected:bg-primary-soft"
            onClick={() => choose(v)}
          >
            <bdi>{v.plate}</bdi> · {v.model} · {v.color}
          </li>
        ))}
      </ul>
    </div>
  );
}
