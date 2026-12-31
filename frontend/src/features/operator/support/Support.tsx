import { useState } from "react";
import { MessagesSquare } from "lucide-react";
import type { CaseView } from "../../../shared/workflow";
import type { OperatorPanelProps } from "../types";
import { Chat } from "../../cases/Chat";
import { CaseDetails } from "./CaseDetails";
import { CaseQueue } from "./CaseQueue";
import { CaseSummary } from "./CaseSummary";
import { Button, EmptyState, InlineAlert } from "../../../design-system";

type SupportProps = OperatorPanelProps & {
  selected: string;
  view: CaseView;
  changeView: (view: CaseView) => void;
  connected: boolean;
  readError: string;
  actionError: string;
  retry: () => void;
};

export function Support(props: SupportProps) {
  const {
    data,
    user,
    run,
    open,
    selected,
    connected,
    readError,
    actionError,
    retry,
  } = props;
  const [lastOpened, setLastOpened] = useState("");
  const ticket = data?.cases.find((c) => c.id === selected);

  return (
    <section
      className="grid min-w-0 content-start gap-4"
      aria-labelledby="support-title"
    >
      <h1 className="sr-only" id="support-title" tabIndex={-1}>
        پنل پشتیبانی
      </h1>
      {actionError && !ticket && <InlineAlert>{actionError}</InlineAlert>}
      <div
        className="group grid items-start gap-4 queue:grid-cols-[22rem_minmax(0,1fr)] panes:h-[calc(100dvh-7rem)] panes:grid-rows-[minmax(0,1fr)] panes:items-stretch"
        data-detail={Boolean(ticket)}
      >
        <CaseQueue
          cases={data?.cases}
          list={data?.list}
          view={props.view}
          changeView={props.changeView}
          userId={user.id}
          selected={selected}
          returnTo={lastOpened}
          connected={connected}
          readError={readError}
          retry={retry}
          openCase={(id) => {
            setLastOpened(id);
            open(id);
          }}
        />
        <div
          className="@container flex min-w-0 flex-col gap-4 panes:min-h-0 max-queue:group-data-[detail=false]:hidden"
          data-queue-detail
        >
          {ticket ? (
            <>
              {actionError && <InlineAlert>{actionError}</InlineAlert>}
              {readError && (
                <div className="grid justify-items-start gap-2 queue:hidden">
                  <InlineAlert>{readError}</InlineAlert>
                  <Button variant="secondary" onClick={retry}>
                    تلاش دوباره
                  </Button>
                </div>
              )}
              <div className="grid min-w-0 content-start items-start gap-4 @2xl:grid-cols-[minmax(0,1fr)_18rem] @4xl:grid-cols-[minmax(0,1fr)_20rem] panes:min-h-0 panes:flex-1 panes:grid-rows-[minmax(0,1fr)] panes:items-stretch">
                <Chat
                  ticket={ticket}
                  user={user}
                  run={run}
                  docked
                  back={() => open("")}
                  actions={
                    <CaseSummary
                      key={ticket.id}
                      c={ticket}
                      run={run}
                      missing={props.missing?.includes("summaries")}
                      error={actionError}
                    />
                  }
                />
                <CaseDetails key={ticket.id} c={ticket} {...props} />
              </div>
            </>
          ) : (
            <EmptyState
              Icon={MessagesSquare}
              title="پرونده‌ای انتخاب نشده است."
              className="flex-1 place-content-center rounded-panel border border-line bg-surface"
            >
              {data?.list?.ids.length ? (
                <p>
                  برای مشاهدهٔ گفتگو و جزئیات، یک پرونده را از فهرست انتخاب کنید.
                </p>
              ) : null}
            </EmptyState>
          )}
        </div>
      </div>
    </section>
  );
}
