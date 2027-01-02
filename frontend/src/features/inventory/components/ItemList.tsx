import { ListSkeleton } from "@/components/ListSkeleton";
import { RetryAlert } from "@/components/RetryAlert";
import { kindNames } from "@/features/cases/constants/kinds";
import {
  ITEMS_PER_PAGE,
  LONGEST_CODE,
  LONGEST_VEHICLE,
} from "@/features/inventory/constants/item-list";
import type {
  ItemListPage,
  ItemView,
} from "@/features/inventory/types/item-view";
import { PackageSearch, Plus, SearchX } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/EmptyState";
import { FilterBar } from "@/components/FilterBar";
import { ListPanel, ListPanelBody } from "@/components/ListPanel";
import { PageControls } from "@/components/PageControls";
import { SearchInput } from "@/components/SearchInput";
import { NativeSelect } from "@/components/ui/native-select";
import { Spinner } from "@/components/ui/spinner";
import { SelectOptions } from "@/components/SelectOptions";
import { availabilityNames } from "@/features/inventory/constants/availability";
import { ItemRow } from "./ItemRow";

export function ItemList({
  list,
  view,
  changeView,
  selected,
  open,
  add,
  error,
  retry,
}: {
  list?: ItemListPage;
  view: ItemView;
  changeView: (view: ItemView) => void;
  selected: string;
  open: (id: string) => void;
  add: () => void;
  error: string;
  retry: () => void;
}) {
  const change = (next: Partial<ItemView>) =>
    changeView({ ...view, page: 1, ...next });
  const filtered = Boolean(
    view.code.trim() || view.vehicle.trim() || view.kind || view.status,
  );
  const more = list ? list.total > view.page * ITEMS_PER_PAGE : false;
  return (
    <ListPanel
      Icon={PackageSearch}
      title="وسایل پیداشده"
      heading="h1"
      status={
        list
          ? `${list.total.toLocaleString("fa-IR")} وسیله`
          : !error && <Spinner label="در حال دریافت" />
      }
      filters={
        <>
          <Button variant="soft" onClick={add}>
            <Plus size={16} aria-hidden="true" />
            ثبت وسیله
          </Button>
          <FilterBar label="جست‌وجو در وسایل پیداشده">
            <SearchInput
              label="کد گزارش"
              placeholder="جست‌وجو با کد گزارش"
              maxLength={LONGEST_CODE}
              value={view.code}
              change={(code) => change({ code })}
            />
            <SearchInput
              label="ماشین یا پلاک"
              placeholder="جست‌وجو با ماشین یا پلاک"
              maxLength={LONGEST_VEHICLE}
              value={view.vehicle}
              change={(vehicle) => change({ vehicle })}
            />
            <div className="grid grid-cols-2 gap-2">
              <NativeSelect
                controlSize="sm"
                aria-label="نوع وسیله"
                value={view.kind}
                onChange={(event) =>
                  change({ kind: event.target.value as ItemView["kind"] })
                }
              >
                <option value="">همهٔ وسایل</option>
                <SelectOptions values={kindNames} />
              </NativeSelect>
              <NativeSelect
                controlSize="sm"
                aria-label="وضعیت"
                value={view.status}
                onChange={(event) =>
                  change({ status: event.target.value as ItemView["status"] })
                }
              >
                <option value="">همهٔ وضعیت‌ها</option>
                <SelectOptions values={availabilityNames} />
              </NativeSelect>
            </div>
          </FilterBar>
        </>
      }
    >
      {error && (
        <RetryAlert className="px-5 pb-5" error={error} retry={retry} />
      )}
      {!list && !error && <ListSkeleton />}
      {list?.items.length === 0 && (
        <EmptyState
          Icon={filtered ? SearchX : PackageSearch}
          title={
            filtered ? "وسیله‌ای پیدا نشد." : "هنوز وسیله‌ای ثبت نشده است."
          }
        />
      )}
      {Boolean(list?.items.length) && (
        <ListPanelBody>
          <ul className="grid gap-1" role="list" aria-label="وسایل">
            {list?.items.map((item) => (
              <li key={item.id}>
                <ItemRow
                  item={item}
                  selected={selected === item.id}
                  open={() => open(item.id)}
                />
              </li>
            ))}
          </ul>
        </ListPanelBody>
      )}
      {(view.page > 1 || more) && (
        <PageControls
          page={view.page}
          more={more}
          change={(page) => change({ page })}
        />
      )}
    </ListPanel>
  );
}
