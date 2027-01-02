import { useState } from "react";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Alert } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";
import type { Trip } from "@/features/trips/types/trip";
import type { Ticket } from "@/features/cases/types/case";
import { CaseRow } from "@/features/cases/components/CaseRow";
import { useTripCases } from "@/features/trips/hooks/useTripCases";
import { FIRST_CASES } from "@/features/trips/constants/paging";

export function TripCases({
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
  const { cases, loading, loadingRest, error, refresh, loadRest } =
    useTripCases(trip, expanded);
  const [showAll, setShowAll] = useState(false);
  const shown = showAll ? cases : cases.slice(0, FIRST_CASES);
  const hidden = trip.case_count - shown.length;
  const allLoaded = cases.length >= trip.case_count;

  async function showMore() {
    if (allLoaded || (await loadRest())) setShowAll(true);
  }

  return (
    <>
      {loading && (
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
          <Alert>{error}</Alert>
          <Button variant="outline" size="sm" onClick={refresh}>
            تلاش دوباره
          </Button>
        </div>
      )}
      {cases.length > 0 && hidden > 0 && (
        <Button
          variant="secondary"
          size="sm"
          className="mt-1 w-full"
          disabled={loadingRest}
          aria-busy={loadingRest}
          onClick={() => void showMore()}
        >
          {loadingRest && <Spinner size={14} />}
          نمایش {hidden.toLocaleString("fa-IR")} پروندهٔ دیگر
        </Button>
      )}
      {showAll && hidden <= 0 && trip.case_count > FIRST_CASES && (
        <Button
          variant="secondary"
          size="sm"
          className="mt-1 w-full"
          onClick={() => setShowAll(false)}
        >
          نمایش کمتر
        </Button>
      )}
      <Button
        variant={reporting ? "outline" : "soft"}
        size="sm"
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
