import { PackageSearch, Plus, SearchX } from "lucide-react";
import {
  Button,
  EmptyState,
  FilterBar,
  InlineAlert,
  ListPanel,
  ListPanelBody,
  PageControls,
  SearchInput,
  Select,
  Spinner,
} from "../../../design-system";
import { Options } from "../../../shared/components/Options";
import { availability } from "../../../shared/workflow";
import { ITEMS_PER_PAGE, type ItemView } from "./inventory-api";
import type { FoundItem } from "./item";
import { ItemRow } from "./ItemRow";

const LONGEST_CODE = 20;
const LONGEST_VEHICLE = 128;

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
  list?: { items: FoundItem[]; total: number };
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
              <Select
                small
                aria-label="نوع وسیله"
                value={view.kind}
                onChange={(event) =>
                  change({ kind: event.target.value as ItemView["kind"] })
                }
              >
                <option value="">همهٔ وسایل</option>
                <Options />
              </Select>
              <Select
                small
                aria-label="وضعیت"
                value={view.status}
                onChange={(event) =>
                  change({ status: event.target.value as ItemView["status"] })
                }
              >
                <option value="">همهٔ وضعیت‌ها</option>
                <Options values={availability} />
              </Select>
            </div>
          </FilterBar>
        </>
      }
    >
      {error && (
        <div className="grid gap-3 px-5 pb-5">
          <InlineAlert>{error}</InlineAlert>
          <Button variant="secondary" onClick={retry}>
            تلاش دوباره
          </Button>
        </div>
      )}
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
