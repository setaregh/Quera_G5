import { useId } from "react";
import type { StaffCase } from "../../../shared/workflow";
import { CaseRow } from "./CaseRow";

export function CaseList({
  listed,
  others,
  showOwner,
  selected,
  returnTo,
  openCase,
}: {
  listed: StaffCase[];
  others: StaffCase[];
  showOwner: boolean;
  selected: string;
  returnTo: string;
  openCase: (id: string) => void;
}) {
  const othersId = useId();
  const row = (ticket: StaffCase, withOwner: boolean, showStatus = false) => (
    <li key={ticket.id}>
      <CaseRow
        ticket={ticket}
        selected={selected === ticket.id}
        returnFocus={returnTo === ticket.id}
        showStatus={showStatus}
        showOwner={withOwner}
        open={() => openCase(ticket.id)}
      />
    </li>
  );

  return (
    <div className="border-t border-line py-3 ps-5 sticky-queue:min-h-0 sticky-queue:flex-1 sticky-queue:overflow-x-hidden sticky-queue:overflow-y-auto scrollbar-soft">
      <div className="grid w-[calc(100cqw-2.5rem)] content-start gap-1">
        {listed.length > 0 ? (
          <ul className="grid gap-1" role="list" aria-label="پرونده‌ها">
            {listed.map((ticket) => row(ticket, showOwner))}
          </ul>
        ) : (
          <p className="py-1.5 text-sm text-muted">در این فهرست پیدا نشد.</p>
        )}
        {others.length > 0 && (
          <>
            <h3
              className="mt-2 border-t border-line pt-3 pb-1 text-sm font-medium text-muted"
              id={othersId}
            >
              بقیهٔ پرونده‌ها
            </h3>
            <ul className="grid gap-1" role="list" aria-labelledby={othersId}>
              {others.map((ticket) => row(ticket, true, true))}
            </ul>
          </>
        )}
      </div>
    </div>
  );
}
