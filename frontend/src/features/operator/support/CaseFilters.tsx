import {
  FilterBar,
  SearchInput,
  SegmentedControl,
  Select,
} from "../../../design-system";
import { Options } from "../../../shared/components/Options";
import { queues, type CaseView, type Queue } from "../../../shared/workflow";

const LONGEST_CODE = 20;
const queueOptions = Object.entries(queues).map(([value, label]) => ({
  value: value as Queue,
  label,
}));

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
        options={queueOptions}
        value={view.queue}
        change={(queue) => change({ queue })}
      />
      <FilterBar label="جست‌وجو در پرونده‌ها">
        <SearchInput
          label="جست‌وجوی پرونده"
          placeholder="جست‌وجو با کد پیگیری"
          maxLength={LONGEST_CODE}
          value={view.code}
          change={(code) => change({ code })}
        />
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
