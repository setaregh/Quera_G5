import { useId } from "react";
import { FolderOpen, Inbox, SearchX } from "lucide-react";
import { CaseList } from "./CaseList";
import { CaseFilters } from "./CaseFilters";
import { PageControls } from "./PageControls";
import { Button, EmptyState, InlineAlert } from "../../../design-system";
import {
  CASES_PER_PAGE,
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

const digits = (value: number) => value.toLocaleString("fa-IR");

function describeCount(count: number, page: number, more: boolean) {
  if (page === 1 && !more) return `${digits(count)} پرونده`;
  const before = (page - 1) * CASES_PER_PAGE;
  return `${digits(before + 1)} تا ${digits(before + count)}`;
}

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
  const headingId = useId();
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
    <section
      className="@container grid min-w-0 rounded-panel border border-line bg-surface max-queue:group-data-[detail=true]:hidden sticky-queue:sticky sticky-queue:top-4 sticky-queue:flex sticky-queue:max-h-[calc(100dvh-2rem)] sticky-queue:flex-col sticky-queue:overflow-hidden"
      aria-labelledby={headingId}
    >
      <div className="grid gap-3 p-5">
        <div className="flex min-h-11 flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <h2
            className="flex items-center gap-2 text-base font-bold"
            id={headingId}
          >
            <FolderOpen className="text-primary" size={18} aria-hidden="true" />
            پرونده‌ها
          </h2>
          <p role="status" className="text-sm text-muted">
            {loading
              ? "در حال دریافت…"
              : ready && describeCount(total, page, ready.more)}
          </p>
        </div>
        <CaseFilters view={view} change={change} />
      </div>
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
    </section>
  );
}
