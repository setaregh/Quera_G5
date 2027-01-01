import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { MessagesSquare } from "lucide-react";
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
import { PassengerList, type PassengerTab } from "./PassengerList";
import { ReportForm } from "./ReportForm";

export function Trips({
  session,
  data,
  view,
  changeView,
  current,
  actionError,
  open,
  run,
  expire,
}: {
  session: Session;
  data?: Extract<Snapshot, { role: "passenger" }>;
  view: CaseView;
  changeView: (view: CaseView) => void;
  current?: Ticket;
  actionError: string;
  open: (id: string) => void;
  run: Run;
  expire: () => void;
}) {
  const { user } = session;
  const [trips, set] = useState<Trip[]>();
  const [error, fail] = useState("");
  const [attempt, retry] = useState(0);
  const [tab, changeTab] = useState<PassengerTab>("cases");
  const [reportTripId, setReportTripId] = useState("");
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
  if (current && current.id !== lastOpened) setLastOpened(current.id);
  const reportTrip = current
    ? undefined
    : trips?.find((trip) => trip.id === reportTripId);

  useLayoutEffect(() => {
    if (reportTripId || !closedReport.current) return;
    document
      .querySelector<HTMLElement>(`[data-report="${closedReport.current}"]`)
      ?.focus();
    closedReport.current = "";
  }, [reportTripId]);

  function openCase(id: string) {
    setReportTripId("");
    open(id);
  }
  function openReport(tripId: string) {
    open("");
    setReportTripId(tripId);
  }
  function closeReport() {
    closedReport.current = reportTripId;
    open("");
    setReportTripId("");
  }
  function showNewCase() {
    setReportTripId("");
    changeTab("cases");
    changeView({ ...view, page: 1 });
    retry((n) => n + 1);
  }

  return (
    <SplitView
      showDetail={Boolean(current || reportTrip)}
      list={
        <PassengerList
          session={session}
          expire={expire}
          trips={trips}
          cases={data?.cases}
          list={data?.list}
          error={error}
          retry={() => retry((n) => n + 1)}
          tab={tab}
          changeTab={changeTab}
          view={view}
          changeView={changeView}
          selected={current?.id ?? ""}
          returnTo={lastOpened}
          openCase={openCase}
          reportTripId={reportTrip?.id ?? ""}
          reportId={reportId}
          openReport={openReport}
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
            onSaved={showNewCase}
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
            back={() => open("")}
          />
        </div>
      )}
      {!current && !reportTrip && (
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
