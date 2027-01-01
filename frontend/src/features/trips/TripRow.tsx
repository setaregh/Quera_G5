import { useId } from "react";
import { ChevronDown, FolderOpen, MapPin, Plus } from "lucide-react";
import type { Session, Trip } from "../../shared/api";
import type { Ticket } from "../../shared/workflow";
import { TripCases } from "./TripCases";
import { TripRoute } from "./TripRoute";
import { TripTime } from "./TripTime";

export function TripRow({
  trip,
  session,
  expire,
  live,
  expanded,
  toggle,
  reporting,
  reportId,
  toggleReport,
  selected,
  returnTo,
  openCase,
}: {
  trip: Trip;
  session: Session;
  expire: () => void;
  live: Ticket[];
  expanded: boolean;
  toggle: () => void;
  reporting: boolean;
  reportId: string;
  toggleReport: () => void;
  selected: string;
  returnTo: string;
  openCase: (id: string) => void;
}) {
  const casesId = useId();
  const hasCases = trip.case_count > 0;
  return (
    <>
      <button
        type="button"
        className="group/row flex w-full cursor-pointer items-center gap-2.5 rounded-control border border-transparent px-2 py-1 text-start font-normal text-ink enabled:hover:bg-canvas disabled:cursor-not-allowed disabled:opacity-[.52] data-active:border-primary/25 data-active:bg-primary-soft"
        aria-expanded={hasCases ? expanded : reporting}
        aria-controls={hasCases ? casesId : reportId}
        data-report={hasCases ? undefined : trip.id}
        data-active={(!hasCases && reporting) || undefined}
        onClick={hasCases ? toggle : toggleReport}
      >
        <span className="grid size-8 flex-none place-items-center rounded-control bg-neutral-bg text-neutral-text group-data-active/row:bg-primary group-data-active/row:text-white">
          <MapPin size={16} aria-hidden="true" />
        </span>
        <span className="grid min-w-0 flex-1 grid-cols-1 leading-normal">
          <strong className="text-sm font-medium">
            <TripRoute trip={trip} />
          </strong>
          <TripTime trip={trip} />
        </span>
        {hasCases ? (
          <>
            <span className="flex flex-none items-center gap-1 text-xs text-primary">
              <FolderOpen size={14} aria-hidden="true" />
              {trip.case_count.toLocaleString("fa-IR")}
              <span className="sr-only">پرونده</span>
            </span>
            <ChevronDown
              className={`flex-none text-muted transition-transform ${expanded ? "rotate-180" : ""}`}
              size={16}
              aria-hidden="true"
            />
          </>
        ) : (
          <span className="flex flex-none items-center gap-1 text-xs text-primary">
            <Plus size={14} aria-hidden="true" />
            گزارش
          </span>
        )}
      </button>
      {hasCases && (
        <div
          id={casesId}
          hidden={!expanded}
          className="ms-6 mt-1 mb-2 border-s border-line ps-2"
        >
          <TripCases
            session={session}
            expire={expire}
            trip={trip}
            expanded={expanded}
            live={live}
            selected={selected}
            returnTo={returnTo}
            openCase={openCase}
            reporting={reporting}
            reportId={reportId}
            toggleReport={toggleReport}
          />
        </div>
      )}
    </>
  );
}
