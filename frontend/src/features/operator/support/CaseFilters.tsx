import { Button, FilterBar, Select } from "../../../design-system";
import { Options } from "../../../shared/components/Options";
import type { CaseView, Queue } from "../../../shared/workflow";
import { CaseSearch } from "./CaseSearch";

const queues: { value: Queue; label: string }[] = [
  { value: "waiting", label: "منتظر کارشناس" },
  { value: "mine", label: "پرونده‌های من" },
  { value: "closed", label: "بسته‌شده" },
];

export function CaseFilters({
  view,
  change,
}: {
  view: CaseView;
  change: (next: Partial<CaseView>) => void;
}) {
  return (
    <>
      <div
        className="flex gap-1.5 rounded-control bg-neutral-bg p-1"
        role="group"
        aria-label="صف پرونده"
      >
        {queues.map(({ value, label }) => (
          <Button
            key={value}
            variant="quiet"
            size="compact"
            className="flex-1 px-1.5! whitespace-nowrap"
            aria-pressed={view.queue === value}
            onClick={() => change({ queue: value })}
          >
            {label}
          </Button>
        ))}
      </div>
      <FilterBar label="جست‌وجو در پرونده‌ها">
        <CaseSearch value={view.code} change={(code) => change({ code })} />
        <Select
          small
          aria-label="نوع وسیله"
          value={view.kind}
          onChange={(event) =>
            change({ kind: event.target.value as CaseView["kind"] })
          }
        >
          <option value="">همهٔ وسایل</option>
          <Options />
        </Select>
      </FilterBar>
    </>
  );
}
