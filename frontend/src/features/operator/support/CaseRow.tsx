import { time, types, type StaffCase } from "../../../shared/workflow";
import { CaseStatusBadge } from "../../cases/CaseStatusBadge";
import { kindIcons } from "../../cases/kindIcons";
import { SupporterIcon } from "../../cases/SupporterIcon";

export function CaseRow({
  ticket,
  selected,
  returnFocus,
  showStatus,
  showOwner,
  open,
}: {
  ticket: StaffCase;
  selected: boolean;
  returnFocus: boolean;
  showStatus: boolean;
  showOwner: boolean;
  open: () => void;
}) {
  const Icon = kindIcons[ticket.kind];
  const last = ticket.messages.at(-1);
  return (
    <button
      type="button"
      className="group/row flex w-full cursor-pointer items-center gap-2.5 rounded-control border border-transparent px-2 py-1 text-start font-normal text-ink enabled:hover:bg-canvas disabled:cursor-not-allowed disabled:opacity-[.52] aria-pressed:border-primary/25 aria-pressed:bg-primary-soft"
      aria-pressed={selected}
      data-queue-return-focus={returnFocus ? "" : undefined}
      onClick={open}
    >
      <span className="grid size-8 flex-none place-items-center rounded-control bg-neutral-bg text-neutral-text group-aria-pressed/row:bg-primary group-aria-pressed/row:text-white">
        <Icon size={16} aria-hidden="true" />
      </span>
      <span className="grid min-w-0 flex-1 leading-normal">
        <span className="flex items-baseline justify-between gap-2">
          <strong className="truncate text-sm font-medium">
            {types[ticket.kind]}
          </strong>
          <bdi className="text-xs text-muted tabular-nums">{ticket.code}</bdi>
        </span>
        <span className="flex items-center justify-between gap-2 text-xs text-muted">
          <bdi className="truncate">{ticket.passenger}</bdi>
          {last && (
            <time className="flex-none" dateTime={last.at}>
              {time(last.at)}
            </time>
          )}
        </span>
        {(showStatus || showOwner) && (
          <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1">
            {showStatus && <CaseStatusBadge small status={ticket.status} />}
            {showOwner && (
              <span className="flex items-center gap-1 text-xs text-muted">
                <SupporterIcon
                  className="flex-none text-primary"
                  size={14}
                  aria-hidden="true"
                />
                <span className="sr-only">کارشناس: </span>
                <bdi>{ticket.owner?.name ?? "بدون کارشناس"}</bdi>
              </span>
            )}
          </span>
        )}
      </span>
    </button>
  );
}
