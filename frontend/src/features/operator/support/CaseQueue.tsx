import { FolderOpen, Inbox, SearchX } from "lucide-react";
import { CaseList } from "./CaseList";
import { CaseFilters } from "./CaseFilters";
import {
  Button,
  EmptyState,
  InlineAlert,
  ListPanel,
  PageControls,
  Spinner,
} from "../../../design-system";
import {
  owns,
  type CasePage,
  type CaseView,
  type Queue,
  type StaffCase,
} from "../../../shared/workflow";

const emptyTexts: Record<Queue, string> = {
  waiting: "پرونده‌ای منتظر کارشناس نیست.",
  mine: "پروندهٔ بازی ندارید.",
  closed: "پروندهٔ بسته‌شده‌ای نیست.",
};

type CaseQueueProps = {
  cases?: StaffCase[];
  list?: CasePage;
  view: CaseView;
  changeView: (view: CaseView) => void;
  userId: string;
  selected: string;
  returnTo: string;
  connected: boolean;
  readError: string;
  retry: () => void;
  openCase: (id: string) => void;
};

export function CaseQueue({
  cases,
  list,
  view,
  changeView,
  userId,
  selected,
  returnTo,
  connected,
  readError,
  retry,
  openCase,
}: CaseQueueProps) {
  const { queue, kind } = view;
  const code = view.code.trim();
  const ready = list?.view === view ? list : undefined;
  const page = ready?.page ?? view.page;
  const change = (next: Partial<CaseView>) =>
    changeView({ ...view, page: 1, ...next });
  const inQueue = (ticket: StaffCase) =>
    queue === "mine" ? owns(ticket, userId) : ticket.status === queue;
  const found = ready?.ids.flatMap(
    (id) => cases?.find((ticket) => ticket.id === id) ?? [],
  );
  const listed = found?.filter(inQueue) ?? [];
  const others = code
    ? (found?.filter((ticket) => !inQueue(ticket)) ?? [])
    : [];
  const total = listed.length + others.length;
  const loading = connected && !ready && !readError;

  return (
    <ListPanel
      Icon={FolderOpen}
      title="پرونده‌ها"
      status={
        loading ? (
          <Spinner label="در حال دریافت" />
        ) : (
          ready && `${ready.total.toLocaleString("fa-IR")} پرونده`
        )
      }
      filters={<CaseFilters view={view} change={change} />}
    >
      {!connected && (
        <div className="grid gap-3 px-5 pb-5">
          <InlineAlert tone="warning">
            سرویس پرونده‌ها هنوز متصل نیست.
          </InlineAlert>
        </div>
      )}
      {readError && (
        <div className="grid gap-3 px-5 pb-5">
          <InlineAlert>{readError}</InlineAlert>
          <Button variant="secondary" onClick={retry}>
            تلاش دوباره
          </Button>
        </div>
      )}
      {found && total === 0 && (
        <EmptyState
          Icon={code || kind ? SearchX : Inbox}
          title={code || kind ? "پرونده‌ای پیدا نشد." : emptyTexts[queue]}
        />
      )}
      {total > 0 && (
        <CaseList
          key={`${queue}:${page}`}
          listed={listed}
          others={others}
          showOwner={queue === "closed"}
          selected={selected}
          returnTo={returnTo}
          openCase={openCase}
        />
      )}
      {(view.page > 1 || list?.more) && (
        <PageControls
          page={page}
          more={ready?.more ?? true}
          change={(next) => change({ page: next })}
        />
      )}
    </ListPanel>
  );
}
