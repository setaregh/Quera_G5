import { useId, useState } from "react";
import { Car, Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { LONGEST_VEHICLE } from "@/features/inventory/constants/item-list";
import { useVehicleSearch } from "@/features/inventory/hooks/useVehicleSearch";
import type { Vehicle } from "@/features/inventory/types/item";
import { vehicleName } from "@/features/inventory/utils/item-names";

export function VehicleLookup({
  selected,
  select,
}: {
  selected?: Vehicle;
  select: (vehicle?: Vehicle) => void;
}) {
  const listId = useId();
  const [query, setQuery] = useState(selected?.plate ?? "");
  const [active, setActive] = useState(-1);
  const [dismissed, dismiss] = useState(false);
  const { searching, vehicles, problem, retry } = useVehicleSearch(
    query,
    !selected && !dismissed,
  );
  const results = vehicles ?? [];

  function statusText() {
    if (searching) return "در حال جست‌وجوی پلاک…";
    if (problem) return problem;
    if (!vehicles) return "";
    return vehicles.length
      ? "خودرو را از فهرست انتخاب کنید."
      : "خودرویی پیدا نشد.";
  }

  function choose(vehicle: Vehicle) {
    select(vehicle);
    setQuery(vehicle.plate);
    setActive(-1);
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
          maxLength={LONGEST_VEHICLE}
          value={query}
          placeholder="حداقل سه حرف یا رقم پلاک"
          onChange={(e) => {
            select(undefined);
            setQuery(e.target.value);
            setActive(-1);
            dismiss(false);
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
              setActive(-1);
              dismiss(true);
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
          <span className={problem ? "text-error-text" : "text-muted"}>
            {statusText()}
          </span>
        )}
      </p>
      {problem && (
        <Button variant="soft" size="sm" onClick={retry}>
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
