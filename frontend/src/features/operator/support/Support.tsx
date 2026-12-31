import { useState } from "react";
import { ArrowRight } from "lucide-react";
import type { OperatorPanelProps } from "../types";
import { Chat } from "../../cases/Chat";
import { CaseDetails } from "./CaseDetails";
import { CaseQueue } from "./CaseQueue";
import { Button, EmptyState, InlineAlert } from "../../../design-system";

type SupportProps = OperatorPanelProps & {
  selected: string;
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
      <h1 className="text-page font-bold" id="support-title" tabIndex={-1}>
        پنل پشتیبانی
      </h1>
      {actionError && !ticket && <InlineAlert>{actionError}</InlineAlert>}
      <div
        className="group grid items-start gap-5 queue:grid-cols-[minmax(17rem,21rem)_minmax(0,1fr)]"
        data-detail={Boolean(ticket)}
      >
        <CaseQueue
          cases={data?.cases}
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
          className="grid min-w-0 content-start gap-4 max-queue:group-data-[detail=false]:hidden"
          data-queue-detail
        >
          {ticket ? (
            <>
              <div>
                <Button variant="secondary" onClick={() => open("")}>
                  <ArrowRight size={16} aria-hidden="true" />
                  بازگشت به صف
                </Button>
              </div>
              {actionError && <InlineAlert>{actionError}</InlineAlert>}
              {readError && (
                <div className="grid justify-items-start gap-2 queue:hidden">
                  <InlineAlert>{readError}</InlineAlert>
                  <Button variant="secondary" onClick={retry}>
                    تلاش دوباره
                  </Button>
                </div>
              )}
              <div className="grid min-w-0 content-start items-start gap-4 xl:grid-cols-[minmax(0,1.65fr)_minmax(0,1fr)]">
                <Chat ticket={ticket} user={user} run={run} />
                <CaseDetails key={ticket.id} c={ticket} {...props} />
              </div>
            </>
          ) : (
            <EmptyState
              title="پرونده‌ای انتخاب نشده است."
              className="rounded-panel border border-dashed border-control bg-surface"
            >
              {data?.cases.length ? (
                <p>
                  برای مشاهدهٔ گفتگو و جزئیات، یک پرونده را از صف انتخاب کنید.
                </p>
              ) : null}
            </EmptyState>
          )}
        </div>
      </div>
    </section>
  );
}
