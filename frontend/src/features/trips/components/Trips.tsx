import { EmptyPane } from "@/components/EmptyPane";
import { PendingPane } from "@/components/PendingPane";
import { RetryAlert } from "@/components/RetryAlert";
import { useId, useLayoutEffect, useRef, useState } from "react";
import { MessagesSquare } from "lucide-react";
import { SplitView } from "@/components/SplitView";
import { Alert } from "@/components/ui/alert";
import { useSession } from "@/features/auth/hooks/useSession";
import { Chat } from "@/features/cases/components/Chat";
import type { Ticket } from "@/features/cases/types/case";
import { useTrips } from "@/features/trips/hooks/useTrips";
import type { RunPassengerAction } from "@/features/trips/types/passenger-action";
import type { PassengerCaseList } from "@/features/trips/types/passenger-case-list";
import type { PassengerPlace } from "@/features/trips/types/passenger-place";
import { placeHref, placeOf } from "@/features/trips/utils/passenger-place";
import { useReadError } from "@/hooks/useReadError";
import { go, goBack, useAddress } from "@/lib/address";
import { PassengerList } from "./PassengerList";
import { ReportForm } from "./ReportForm";

export function Trips({
  list,
  ready,
  current,
  missing,
  listError = "",
  chatError = "",
  retry,
  actionError,
  run,
}: {
  list?: PassengerCaseList;
  ready: boolean;
  current?: Ticket;
  missing: boolean;
  listError?: string;
  chatError?: string;
  retry: () => void;
  actionError: string;
  run: RunPassengerAction;
}) {
  const { user } = useSession();
  const trips = useTrips();
  const tripsError = useReadError(trips);
  const place = placeOf(useAddress());
  const { openCase, reportTrip: reportTripId } = place;
  const [lastOpened, setLastOpened] = useState("");
  const reportId = useId();
  const closedReport = useRef("");
  if (openCase && openCase !== lastOpened) setLastOpened(openCase);
  const shown = current?.loading && chatError ? undefined : current;
  const reportTrip = trips.data?.find((trip) => trip.id === reportTripId);

  useLayoutEffect(() => {
    if (reportTripId || !closedReport.current) return;
    document
      .querySelector<HTMLElement>(`[data-report="${closedReport.current}"]`)
      ?.focus();
    closedReport.current = "";
  }, [reportTripId]);

  const move = (next: Partial<PassengerPlace>, replace = false) =>
    go(placeHref({ ...place, ...next }), { replace });
  const back = () =>
    goBack(placeHref({ ...place, openCase: "", reportTrip: "" }));
  function closeReport() {
    closedReport.current = reportTripId;
    back();
  }

  return (
    <SplitView
      showDetail={Boolean(openCase || reportTripId)}
      list={
        <PassengerList
          trips={trips.data}
          list={list}
          ready={ready}
          live={[...(current ? [current] : []), ...(list?.cases ?? [])]}
          tripsError={tripsError}
          casesError={listError}
          retry={() => {
            void trips.refetch();
            retry();
          }}
          place={place}
          move={move}
          selected={openCase}
          returnTo={lastOpened}
          openCase={(id) => move({ openCase: id, reportTrip: "" })}
          reportTripId={reportTrip?.id ?? ""}
          reportId={reportId}
          openReport={(trip) =>
            move({ tab: "trips", reportTrip: trip, openCase: "" })
          }
          closeReport={closeReport}
        />
      }
    >
      {actionError && <Alert>{actionError}</Alert>}
      <div
        id={reportId}
        className="panes:min-h-0 panes:flex-1"
        hidden={!reportTrip}
      >
        {reportTrip && (
          <ReportForm
            key={reportTrip.id}
            trip={reportTrip}
            userId={user.id}
            run={run}
            close={closeReport}
          />
        )}
      </div>
      {reportTripId && !reportTrip && (
        <PendingPane
          missing={Boolean(trips.data)}
          missingTitle="این سفر پیدا نشد."
          error={tripsError}
          retry={() => void trips.refetch()}
          back={back}
        />
      )}
      {shown && chatError && (
        <div className={listError ? "queue:hidden" : ""}>
          <RetryAlert error={chatError} retry={retry} />
        </div>
      )}
      {shown && (
        <div className="panes:min-h-0 panes:flex-1">
          <Chat
            key={shown.id}
            ticket={shown}
            user={user}
            run={run}
            docked
            back={back}
          />
        </div>
      )}
      {openCase && !shown && (
        <PendingPane
          missing={missing}
          missingTitle="این پرونده پیدا نشد."
          error={chatError}
          retry={retry}
          back={back}
        />
      )}
      {!openCase && !reportTripId && (
        <EmptyPane Icon={MessagesSquare} title="چیزی در ماشین جا گذاشته‌اید؟">
          <p>
            {list?.cases.length
              ? "یکی از پرونده‌ها را باز کنید، یا از «سفرهای من» گزارش جدید ثبت کنید."
              : "سفری را که وسیله در آن جا مانده از فهرست انتخاب کنید."}
          </p>
        </EmptyPane>
      )}
    </SplitView>
  );
}
