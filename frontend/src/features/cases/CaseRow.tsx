import type { ReactNode } from "react";
import { time, types, type Ticket } from "../../shared/workflow";
import { CaseStatusBadge } from "./CaseStatusBadge";
import { kindIcons } from "./kindIcons";
import { SupporterIcon } from "./SupporterIcon";

export function CaseRow({
  ticket,
  subtitle,
  selected,
  returnFocus,
  showStatus = false,
  showOwner = false,
  filled = false,
  open,
}: {
  ticket: Ticket;
  subtitle?: ReactNode;
  selected: boolean;
  returnFocus: boolean;
  showStatus?: boolean;
  showOwner?: boolean;
  filled?: boolean;
  open: () => void;
}) {
  const Icon = kindIcons[ticket.kind];
  const shownTime = ticket.created ?? ticket.messages.at(-1)?.at;
  return (
    <button
      type="button"
      className={`group/row flex w-full cursor-pointer items-center gap-2.5 rounded-control border border-transparent px-2 py-1 text-start font-normal text-ink ${filled ? "bg-canvas/70 not-aria-pressed:enabled:hover:bg-neutral-bg" : "not-aria-pressed:enabled:hover:bg-canvas"} disabled:cursor-not-allowed disabled:opacity-[.52] aria-pressed:border-primary/25 aria-pressed:bg-primary-soft`}
      aria-pressed={selected}
      data-queue-return-focus={returnFocus ? "" : undefined}
      onClick={open}
    >
      <span
        className={`grid size-8 flex-none place-items-center rounded-control text-neutral-text group-aria-pressed/row:bg-primary group-aria-pressed/row:text-white ${filled ? "bg-surface" : "bg-neutral-bg"}`}
      >
        <Icon size={16} aria-hidden="true" />
      </span>
      <span className="grid min-w-0 flex-1 grid-cols-1 leading-normal">
        <span className="flex items-baseline justify-between gap-2">
          <strong className="truncate text-sm font-medium">
            {types[ticket.kind]}
          </strong>
          <bdi className="text-xs text-muted tabular-nums">{ticket.code}</bdi>
        </span>
        <span className="flex items-center justify-between gap-2 text-xs text-muted">
          <span className="truncate">{subtitle}</span>
          {shownTime && (
            <time className="flex-none" dateTime={shownTime}>
              {time(shownTime)}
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
