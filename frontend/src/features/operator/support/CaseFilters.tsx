import { FilterBar, SegmentedControl, Select } from "../../../design-system";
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
      <SegmentedControl
        label="صف پرونده"
        options={queues}
        value={view.queue}
        change={(queue) => change({ queue })}
      />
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
