import { types } from "../../../shared/workflow";
import { kindIcons } from "../../cases/kindIcons";
import { codesOf, vehicleName, type FoundItem } from "./item";
import { ItemStatusBadge } from "./ItemStatusBadge";

export function ItemRow({
  item,
  selected,
  open,
}: {
  item: FoundItem;
  selected: boolean;
  open: () => void;
}) {
  const [report] = item.reports;
  const Icon = kindIcons[report.kind];
  return (
    <button
      type="button"
      className="group/row flex w-full cursor-pointer items-center gap-2.5 rounded-control border border-transparent px-2 py-1.5 text-start font-normal text-ink not-aria-pressed:enabled:hover:bg-canvas disabled:cursor-not-allowed disabled:opacity-[.52] aria-pressed:border-primary/25 aria-pressed:bg-primary-soft"
      aria-pressed={selected}
      onClick={open}
    >
      <span className="grid size-8 flex-none place-items-center rounded-control bg-neutral-bg text-neutral-text group-aria-pressed/row:bg-primary group-aria-pressed/row:text-white">
        <Icon size={16} aria-hidden="true" />
      </span>
      <span className="grid min-w-0 flex-1 grid-cols-1 leading-normal">
        <span className="flex items-baseline justify-between gap-2">
          <strong className="truncate text-sm font-medium">
            {types[report.kind]}
          </strong>
          <bdi className="text-xs text-muted tabular-nums">{codesOf(item)}</bdi>
        </span>
        <span className="flex items-center justify-between gap-2 text-xs text-muted">
          <span className="truncate">
            {vehicleName(report.vehicle)} · <bdi>{report.vehicle.plate}</bdi>
          </span>
          <ItemStatusBadge small status={item.status} />
        </span>
      </span>
    </button>
  );
}
