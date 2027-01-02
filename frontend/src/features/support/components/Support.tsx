import { EmptyPane } from "@/components/EmptyPane";
import { PendingPane } from "@/components/PendingPane";
import { RetryAlert } from "@/components/RetryAlert";
import type { ReadErrors } from "@/features/support/types/read-errors";
import { useState } from "react";
import { MessagesSquare } from "lucide-react";
import { SplitView } from "@/components/SplitView";
import { Alert } from "@/components/ui/alert";
import type { User } from "@/features/auth/types/session";
import { Chat } from "@/features/cases/components/Chat";
import type {
  CaseListPage,
  CaseView,
} from "@/features/support/types/case-list";
import type { Staff, StaffCase } from "@/features/support/types/staff-case";
import type { RunSupportAction } from "@/features/support/types/support-action";
import { CaseDetails } from "./CaseDetails";
import { CaseQueue } from "./CaseQueue";
import { CaseSummary } from "./CaseSummary";

export function Support({
  user,
  view,
  changeView,
  list,
  ready,
  selected,
  ticket,
  missing,
  staff,
  errors,
  retry,
  run,
  actionError,
  open,
  back,
  openItem,
}: {
  user: User;
  view: CaseView;
  changeView: (view: CaseView) => void;
  list?: CaseListPage;
  ready: boolean;
  selected: string;
  ticket?: StaffCase;
  missing: boolean;
  staff?: Staff[];
  errors: ReadErrors;
  retry: () => void;
  run: RunSupportAction;
  actionError: string;
  open: (id: string) => void;
  back: () => void;
  openItem: (id: string) => void;
}) {
  const [lastOpened, setLastOpened] = useState("");
  if (selected && selected !== lastOpened) setLastOpened(selected);
  const shown = ticket?.loading && errors.ticket ? undefined : ticket;

  return (
    <section
      className="grid min-w-0 content-start gap-4"
      aria-labelledby="support-title"
    >
      <h1 className="sr-only" id="support-title" tabIndex={-1}>
        پنل پشتیبانی
      </h1>
      {actionError && !shown && <Alert>{actionError}</Alert>}
      <SplitView
        showDetail={Boolean(selected)}
        list={
          <CaseQueue
            list={list}
            ready={ready}
            view={view}
            changeView={changeView}
            userId={user.id}
            selected={selected}
            returnTo={lastOpened}
            readError={errors.list}
            retry={retry}
            openCase={open}
          />
        }
      >
        {shown && errors.ticket && (
          <div className={errors.list ? "queue:hidden" : ""}>
            <RetryAlert error={errors.ticket} retry={retry} />
          </div>
        )}
        {shown ? (
          <>
            {actionError && <Alert>{actionError}</Alert>}
            <div className="grid min-w-0 content-start items-start gap-4 @2xl:grid-cols-[minmax(0,1fr)_18rem] @4xl:grid-cols-[minmax(0,1fr)_20rem] panes:min-h-0 panes:flex-1 panes:grid-rows-[minmax(0,1fr)] panes:items-stretch">
              <Chat
                ticket={shown}
                user={user}
                run={async (action) => action.type === "send" && run(action)}
                docked
                back={back}
                actions={
                  <CaseSummary
                    key={shown.id}
                    c={shown}
                    run={run}
                    error={actionError}
                    readError={errors.summary}
                    retry={retry}
                  />
                }
              />
              <CaseDetails
                key={shown.id}
                c={shown}
                user={user}
                run={run}
                staff={staff}
                staffError={errors.staff}
                actionError={actionError}
                openItem={openItem}
              />
            </div>
          </>
        ) : selected ? (
          <PendingPane
            missing={missing}
            missingTitle="این پرونده پیدا نشد."
            error={errors.ticket}
            retry={retry}
            back={back}
          />
        ) : (
          <EmptyPane Icon={MessagesSquare} title="پرونده‌ای انتخاب نشده است.">
            {list?.cases.length ? (
              <p>
                برای مشاهدهٔ گفتگو و جزئیات، یک پرونده را از فهرست انتخاب کنید.
              </p>
            ) : null}
          </EmptyPane>
        )}
      </SplitView>
    </section>
  );
}
