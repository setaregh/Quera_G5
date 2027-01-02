import { FolderOpen, Inbox, SearchX } from "lucide-react";
import { EmptyState } from "@/components/EmptyState";
import { ListPanel } from "@/components/ListPanel";
import { ListSkeleton } from "@/components/ListSkeleton";
import { PageControls } from "@/components/PageControls";
import { RetryAlert } from "@/components/RetryAlert";
import { Spinner } from "@/components/ui/spinner";
import { owns } from "@/features/cases/utils/owns";
import { emptyQueueTexts } from "@/features/support/constants/queues";
import type {
  CaseListPage,
  CaseView,
} from "@/features/support/types/case-list";
import type { StaffCase } from "@/features/support/types/staff-case";
import { CaseFilters } from "./CaseFilters";
import { CaseList } from "./CaseList";

export function CaseQueue({
  list,
  ready,
  view,
  changeView,
  userId,
  selected,
  returnTo,
  readError,
  retry,
  openCase,
}: {
  list?: CaseListPage;
  ready: boolean;
  view: CaseView;
  changeView: (view: CaseView) => void;
  userId: string;
  selected: string;
  returnTo: string;
  readError: string;
  retry: () => void;
  openCase: (id: string) => void;
}) {
  const { queue, kind } = view;
  const code = view.code.trim();
  const shown = ready ? list : undefined;
  const page = shown?.page ?? view.page;
  const change = (next: Partial<CaseView>) =>
    changeView({ ...view, page: 1, ...next });
  const inQueue = (ticket: StaffCase) =>
    queue === "mine" ? owns(ticket, userId) : ticket.status === queue;
  const listed = shown?.cases.filter(inQueue) ?? [];
  const others = code
    ? (shown?.cases.filter((ticket) => !inQueue(ticket)) ?? [])
    : [];
  const total = listed.length + others.length;

  return (
    <ListPanel
      Icon={FolderOpen}
      title="پرونده‌ها"
      status={
        shown
          ? `${shown.total.toLocaleString("fa-IR")} پرونده`
          : !readError && <Spinner label="در حال دریافت" />
      }
      filters={<CaseFilters view={view} change={change} />}
    >
      {readError && (
        <RetryAlert className="px-5 pb-5" error={readError} retry={retry} />
      )}
      {!shown && !readError && <ListSkeleton />}
      {shown && total === 0 && (
        <EmptyState
          Icon={code || kind ? SearchX : Inbox}
          title={code || kind ? "پرونده‌ای پیدا نشد." : emptyQueueTexts[queue]}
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
          more={shown?.more ?? true}
          change={(next) => change({ page: next })}
        />
      )}
    </ListPanel>
  );
}
