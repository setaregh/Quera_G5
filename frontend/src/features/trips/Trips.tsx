import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { MessagesSquare } from "lucide-react";
import { go, goBack, useAddress } from "../../shared/address";
import {
  errorText,
  HttpError,
  request,
  type Session,
  type Trip,
} from "../../shared/api";
import type { CaseView, Run, Snapshot, Ticket } from "../../shared/workflow";
import { EmptyState, InlineAlert, SplitView } from "../../design-system";
import { Chat } from "../cases/Chat";
import { UnopenedCase } from "../cases/UnopenedCase";
import { PassengerList } from "./PassengerList";
import { placeHref, placeOf, type PassengerPlace } from "./passenger-place";
import { ReportForm } from "./ReportForm";

export function Trips({
  session,
  data,
  view,
  current,
  actionError,
  run,
  expire,
}: {
  session: Session;
  data?: Extract<Snapshot, { role: "passenger" }>;
  view: CaseView;
  current?: Ticket;
  actionError: string;
  run: Run;
  expire: () => void;
}) {
  const { user } = session;
  const [trips, set] = useState<Trip[]>();
  const [error, fail] = useState("");
  const [attempt, retry] = useState(0);
  const place = placeOf(useAddress());
  const { openCase, reportTrip: reportTripId } = place;
  const [lastOpened, setLastOpened] = useState("");
  const reportId = useId();
  const closedReport = useRef("");
  useEffect(() => {
    let active = true;
    fail("");
    request<Trip[]>("trips", session.token)
      .then((t) => {
        if (active) set(t);
      })
      .catch((e) => {
        if (active) {
          if (e instanceof HttpError && e.status === 401) expire();
          else fail(errorText(e));
        }
      });
    return () => {
      active = false;
    };
  }, [attempt, session, expire]);
  if (openCase && openCase !== lastOpened) setLastOpened(openCase);
  const reportTrip = trips?.find((trip) => trip.id === reportTripId);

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
      showDetail={Boolean(openCase || reportTrip)}
      list={
        <PassengerList
          session={session}
          expire={expire}
          trips={trips}
          cases={data?.cases}
          list={data?.list}
          error={error}
          retry={() => retry((n) => n + 1)}
          place={place}
          move={move}
          view={view}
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
      {actionError && <InlineAlert>{actionError}</InlineAlert>}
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
            disabled={!data}
            run={run}
            close={closeReport}
            onSaved={() => retry((n) => n + 1)}
          />
        )}
      </div>
      {current && (
        <div className="panes:min-h-0 panes:flex-1">
          <Chat
            key={current.id}
            ticket={current}
            user={user}
            run={run}
            docked
            back={back}
          />
        </div>
      )}
      {openCase && !current && (
        <UnopenedCase missing={data?.missing === openCase} back={back} />
      )}
      {!openCase && !reportTrip && (
        <EmptyState
          Icon={MessagesSquare}
          title="چیزی در ماشین جا گذاشته‌اید؟"
          className="flex-1 place-content-center rounded-panel border border-line bg-surface"
        >
          <p>
            {data?.cases.length
              ? "یکی از پرونده‌ها را باز کنید، یا از «سفرهای من» گزارش جدید ثبت کنید."
              : "سفری را که وسیله در آن جا مانده از فهرست انتخاب کنید."}
          </p>
        </EmptyState>
      )}
    </SplitView>
  );
}
