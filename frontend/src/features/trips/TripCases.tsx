import { useState } from "react";
import { Plus } from "lucide-react";
import { Button, InlineAlert, Spinner } from "../../design-system";
import type { Session, Trip } from "../../shared/api";
import type { Ticket } from "../../shared/workflow";
import { CaseRow } from "../cases/CaseRow";
import { FIRST_CASES, useTripCases } from "./useTripCases";

export function TripCases({
  session,
  expire,
  trip,
  expanded,
  live,
  selected,
  returnTo,
  openCase,
  reporting,
  reportId,
  toggleReport,
}: {
  session: Session;
  expire: () => void;
  trip: Trip;
  expanded: boolean;
  live: Ticket[];
  selected: string;
  returnTo: string;
  openCase: (id: string) => void;
  reporting: boolean;
  reportId: string;
  toggleReport: () => void;
}) {
  const { cases, loading, error, refresh, loadRest } = useTripCases({
    session,
    trip,
    expanded,
    expire,
  });
  const [showAll, setShowAll] = useState(false);
  const shown = showAll ? cases : cases.slice(0, FIRST_CASES);
  const hidden = trip.case_count - shown.length;
  const allLoaded = cases.length >= trip.case_count;

  async function showMore() {
    if (allLoaded || (await loadRest())) setShowAll(true);
  }

  return (
    <>
      {!cases.length && loading === "list" && (
        <p role="status" className="flex justify-center py-2">
          <Spinner label="در حال دریافت" />
        </p>
      )}
      {cases.length > 0 && (
        <ul className="grid gap-1" role="list" aria-label="پرونده‌های این سفر">
          {shown.map((ticket) => (
            <li key={ticket.id}>
              <CaseRow
                ticket={live.find(({ id }) => id === ticket.id) ?? ticket}
                selected={selected === ticket.id}
                returnFocus={returnTo === ticket.id}
                showStatus
                filled
                open={() => openCase(ticket.id)}
              />
            </li>
          ))}
        </ul>
      )}
      {error && (
        <div className="grid gap-2 py-1">
          <InlineAlert>{error}</InlineAlert>
          <Button
            variant="secondary"
            size="compact"
            onClick={() => void refresh()}
          >
            تلاش دوباره
          </Button>
        </div>
      )}
      {cases.length > 0 && hidden > 0 && (
        <Button
          variant="quiet"
          size="compact"
          className="mt-1 w-full"
          disabled={loading === "rest"}
          aria-busy={loading === "rest"}
          onClick={() => void showMore()}
        >
          {loading === "rest" && <Spinner size={14} />}
          نمایش {hidden.toLocaleString("fa-IR")} پروندهٔ دیگر
        </Button>
      )}
      {showAll && hidden <= 0 && trip.case_count > FIRST_CASES && (
        <Button
          variant="quiet"
          size="compact"
          className="mt-1 w-full"
          onClick={() => setShowAll(false)}
        >
          نمایش کمتر
        </Button>
      )}
      <Button
        variant={reporting ? "secondary" : "soft"}
        size="compact"
        className="mt-1 w-full"
        aria-expanded={reporting}
        aria-controls={reportId}
        data-report={trip.id}
        onClick={toggleReport}
      >
        <Plus size={14} aria-hidden="true" />
        گزارش جدید برای این سفر
      </Button>
    </>
  );
}
