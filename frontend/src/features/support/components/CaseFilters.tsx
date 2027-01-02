import { kindNames } from "@/features/cases/constants/kinds";
import { LONGEST_CODE } from "@/features/support/constants/case-list";
import { FilterBar } from "@/components/FilterBar";
import { SearchInput } from "@/components/SearchInput";
import { SegmentedControl } from "@/components/SegmentedControl";
import { NativeSelect } from "@/components/ui/native-select";
import { SelectOptions } from "@/components/SelectOptions";
import { queueOptions } from "@/features/support/constants/queues";
import type { CaseView, Queue } from "@/features/support/types/case-list";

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
        <NativeSelect
          controlSize="sm"
          aria-label="نوع وسیله"
          value={view.kind}
          onChange={(event) =>
            change({ kind: event.target.value as CaseView["kind"] })
          }
        >
          <option value="">همهٔ وسایل</option>
          <SelectOptions values={kindNames} />
        </NativeSelect>
      </FilterBar>
    </>
  );
}
