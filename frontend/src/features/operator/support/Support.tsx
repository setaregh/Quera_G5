import { useState } from "react";
import { MessagesSquare } from "lucide-react";
import type { CaseView } from "../../../shared/workflow";
import type { OperatorPanelProps } from "../types";
import { Chat } from "../../cases/Chat";
import { UnopenedCase } from "../../cases/UnopenedCase";
import { CaseDetails } from "./CaseDetails";
import { CaseQueue } from "./CaseQueue";
import { CaseSummary } from "./CaseSummary";
import {
  Button,
  EmptyState,
  InlineAlert,
  SplitView,
} from "../../../design-system";

type SupportProps = OperatorPanelProps & {
  selected: string;
  view: CaseView;
  changeView: (view: CaseView) => void;
  connected: boolean;
  readError: string;
  actionError: string;
  retry: () => void;
  openItem: (id: string) => void;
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
  if (selected && selected !== lastOpened) setLastOpened(selected);

  return (
    <section
      className="grid min-w-0 content-start gap-4"
      aria-labelledby="support-title"
    >
      <h1 className="sr-only" id="support-title" tabIndex={-1}>
        پنل پشتیبانی
      </h1>
      {actionError && !ticket && <InlineAlert>{actionError}</InlineAlert>}
      <SplitView
        showDetail={Boolean(selected)}
        list={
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
            openCase={open}
          />
        }
      >
        {selected && readError && (
          <div className="grid justify-items-start gap-2 queue:hidden">
            <InlineAlert>{readError}</InlineAlert>
            <Button variant="secondary" onClick={retry}>
              تلاش دوباره
            </Button>
          </div>
        )}
        {ticket ? (
          <>
            {actionError && <InlineAlert>{actionError}</InlineAlert>}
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
                    error={actionError}
                  />
                }
              />
              <CaseDetails key={ticket.id} c={ticket} {...props} />
            </div>
          </>
        ) : selected ? (
          <UnopenedCase
            missing={data?.missing === selected}
            back={() => open("")}
          />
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
      </SplitView>
    </section>
  );
}
