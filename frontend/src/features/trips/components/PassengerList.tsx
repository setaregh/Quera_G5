import { FolderOpen, Route } from "lucide-react";
import { EmptyState } from "@/components/EmptyState";
import { ListPanel, ListPanelBody } from "@/components/ListPanel";
import { ListSkeleton } from "@/components/ListSkeleton";
import { PageControls } from "@/components/PageControls";
import { RetryAlert } from "@/components/RetryAlert";
import { SegmentedControl } from "@/components/SegmentedControl";
import { Spinner } from "@/components/ui/spinner";
import { CaseRow } from "@/features/cases/components/CaseRow";
import type { Ticket } from "@/features/cases/types/case";
import { TRIPS_PER_PAGE } from "@/features/trips/constants/paging";
import { tabs } from "@/features/trips/constants/tabs";
import type { PassengerCaseList } from "@/features/trips/types/passenger-case-list";
import type { PassengerPlace } from "@/features/trips/types/passenger-place";
import type { Trip } from "@/features/trips/types/trip";
import { TripRoute } from "./TripRoute";
import { TripRow } from "./TripRow";

const digits = (value: number) => value.toLocaleString("fa-IR");

export function PassengerList({
  trips,
  list,
  ready,
  live,
  tripsError,
  casesError,
  retry,
  place,
  move,
  selected,
  returnTo,
  openCase,
  reportTripId,
  reportId,
  openReport,
  closeReport,
}: {
  trips?: Trip[];
  list?: PassengerCaseList;
  ready: boolean;
  live: Ticket[];
  tripsError: string;
  casesError: string;
  retry: () => void;
  place: PassengerPlace;
  move: (next: Partial<PassengerPlace>, replace?: boolean) => void;
  selected: string;
  returnTo: string;
  openCase: (id: string) => void;
  reportTripId: string;
  reportId: string;
  openReport: (tripId: string) => void;
  closeReport: () => void;
}) {
  const { tab, expandedTrip } = place;
  const caseCount = trips?.reduce((sum, trip) => sum + trip.case_count, 0) ?? 0;
  const hasCases = caseCount > 0;
  const showCases = hasCases && tab === "cases";
  const error = tripsError || (showCases ? casesError : "");
  const casePage = ready ? list : undefined;
  const tripPages = Math.max(
    Math.ceil((trips?.length ?? 0) / TRIPS_PER_PAGE),
    1,
  );
  const tripPage = Math.min(place.tripsPage, tripPages);
  const tripRows =
    trips?.slice((tripPage - 1) * TRIPS_PER_PAGE, tripPage * TRIPS_PER_PAGE) ??
    [];
  const loaded = Boolean(showCases ? casePage : trips);
  const page = showCases ? place.page : tripPage;
  const more = showCases ? (casePage?.more ?? true) : tripPage < tripPages;
  const count = showCases
    ? `${digits(caseCount)} پرونده`
    : `${digits(trips?.length ?? 0)} سفر`;

  return (
    <ListPanel
      Icon={hasCases ? FolderOpen : Route}
      title={hasCases ? "سفرها و پرونده‌ها" : "سفرهای من"}
      heading="h1"
      status={loaded ? count : !error && <Spinner label="در حال دریافت" />}
      filters={
        hasCases ? (
          <SegmentedControl
            label="بخش‌های فهرست"
            options={tabs}
            value={tab}
            change={(next) => move({ tab: next })}
          />
        ) : (
          loaded &&
          tripRows.length > 0 && (
            <p className="text-sm text-muted">
              برای ثبت گزارش، روی سفر خود بزنید.
            </p>
          )
        )
      }
    >
      {error && (
        <RetryAlert className="px-5 pb-5" error={error} retry={retry} />
      )}
      {!loaded && !error && <ListSkeleton />}
      {loaded && !showCases && !tripRows.length && (
        <EmptyState Icon={Route} title="هنوز سفری ثبت نشده است." />
      )}
      {loaded && (showCases || tripRows.length > 0) && (
        <ListPanelBody key={`${showCases}:${page}`}>
          <ul
            className="grid gap-1"
            role="list"
            aria-label={showCases ? "پرونده‌ها" : "سفرها"}
          >
            {showCases
              ? casePage?.cases.map((ticket) => {
                  const trip = trips?.find((t) => t.id === ticket.trip);
                  return (
                    <li key={ticket.id}>
                      <CaseRow
                        ticket={ticket}
                        subtitle={trip && <TripRoute trip={trip} />}
                        selected={selected === ticket.id}
                        returnFocus={returnTo === ticket.id}
                        showStatus
                        open={() => openCase(ticket.id)}
                      />
                    </li>
                  );
                })
              : tripRows.map((trip) => {
                  const reporting = reportTripId === trip.id;
                  return (
                    <li key={trip.id}>
                      <TripRow
                        trip={trip}
                        live={live}
                        expanded={expandedTrip === trip.id}
                        toggle={() =>
                          move(
                            {
                              expandedTrip:
                                expandedTrip === trip.id ? "" : trip.id,
                            },
                            true,
                          )
                        }
                        reporting={reporting}
                        reportId={reportId}
                        toggleReport={() =>
                          reporting ? closeReport() : openReport(trip.id)
                        }
                        selected={selected}
                        returnTo={returnTo}
                        openCase={openCase}
                      />
                    </li>
                  );
                })}
          </ul>
        </ListPanelBody>
      )}
      {(page > 1 || (loaded && more)) && (
        <PageControls
          page={page}
          more={more}
          change={(next) =>
            move(showCases ? { page: next } : { tripsPage: next })
          }
        />
      )}
    </ListPanel>
  );
}
