import { FolderOpen, Route } from "lucide-react";
import {
  Button,
  EmptyState,
  InlineAlert,
  ListPanel,
  ListPanelBody,
  PageControls,
  SegmentedControl,
  Spinner,
} from "../../design-system";
import type { Session, Trip } from "../../shared/api";
import type { CasePage, CaseView, Ticket } from "../../shared/workflow";
import { CaseRow } from "../cases/CaseRow";
import type { PassengerPlace, PassengerTab } from "./passenger-place";
import { TripRoute } from "./TripRoute";
import { TripRow } from "./TripRow";

const TRIPS_PER_PAGE = 10;

const tabs: { value: PassengerTab; label: string }[] = [
  { value: "cases", label: "پرونده‌های من" },
  { value: "trips", label: "سفرهای من" },
];
const digits = (value: number) => value.toLocaleString("fa-IR");

export function PassengerList({
  session,
  expire,
  trips,
  cases,
  list,
  error,
  retry,
  place,
  move,
  view,
  selected,
  returnTo,
  openCase,
  reportTripId,
  reportId,
  openReport,
  closeReport,
}: {
  session: Session;
  expire: () => void;
  trips?: Trip[];
  cases?: Ticket[];
  list?: Omit<CasePage, "total">;
  error: string;
  retry: () => void;
  place: PassengerPlace;
  move: (next: Partial<PassengerPlace>, replace?: boolean) => void;
  view: CaseView;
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
  const casePage = list?.view === view ? list : undefined;
  const tripPages = Math.max(
    Math.ceil((trips?.length ?? 0) / TRIPS_PER_PAGE),
    1,
  );
  const tripPage = Math.min(place.tripsPage, tripPages);
  const tripRows =
    trips?.slice((tripPage - 1) * TRIPS_PER_PAGE, tripPage * TRIPS_PER_PAGE) ??
    [];
  const ready = Boolean(showCases ? casePage : trips);
  const page = showCases ? view.page : tripPage;
  const more = showCases ? (casePage?.more ?? true) : tripPage < tripPages;
  const count = showCases
    ? `${digits(caseCount)} پرونده`
    : `${digits(trips?.length ?? 0)} سفر`;

  return (
    <ListPanel
      Icon={hasCases ? FolderOpen : Route}
      title={hasCases ? "سفرها و پرونده‌ها" : "سفرهای من"}
      heading="h1"
      status={ready ? count : !error && <Spinner label="در حال دریافت" />}
      filters={
        hasCases ? (
          <SegmentedControl
            label="بخش‌های فهرست"
            options={tabs}
            value={tab}
            change={(next) => move({ tab: next })}
          />
        ) : (
          ready &&
          tripRows.length > 0 && (
            <p className="text-sm text-muted">
              برای ثبت گزارش، روی سفر خود بزنید.
            </p>
          )
        )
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
      {ready && !showCases && !tripRows.length && (
        <EmptyState Icon={Route} title="هنوز سفری ثبت نشده است." />
      )}
      {ready && (showCases || tripRows.length > 0) && (
        <ListPanelBody key={`${showCases}:${page}`}>
          <ul
            className="grid gap-1"
            role="list"
            aria-label={showCases ? "پرونده‌ها" : "سفرها"}
          >
            {showCases
              ? (casePage?.ids ?? []).map((id) => {
                  const ticket = cases?.find((c) => c.id === id);
                  if (!ticket) return null;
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
                        session={session}
                        expire={expire}
                        live={cases ?? []}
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
      {(page > 1 || (ready && more)) && (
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
