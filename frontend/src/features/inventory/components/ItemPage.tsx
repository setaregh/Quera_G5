import { useEffect, useRef, useState } from "react";
import { ArrowRight, FolderSearch, History, Info, Merge } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/EmptyState";
import { formatTime } from "@/lib/format-time";
import { kindNames } from "@/features/cases/constants/kinds";
import type { RunInventoryAction } from "@/features/inventory/types/item-action";
import { kindIcons } from "@/features/cases/constants/kind-icons";
import { codesOf } from "@/features/inventory/utils/item-names";
import type { ItemDetails, ItemReport } from "@/features/inventory/types/item";
import { ItemStatusBadge } from "./ItemStatusBadge";
import { MatchCard } from "./MatchCard";
import { MergeDialog } from "./MergeDialog";
import { ReportDetails } from "./ReportDetails";
import { ReservationDetails } from "./ReservationDetails";

export function ItemPage({
  item,
  userId,
  run,
  error,
  edit,
  openCase,
  back,
}: {
  item: ItemDetails;
  userId: string;
  run: RunInventoryAction;
  error: string;
  edit: (report: ItemReport) => void;
  openCase: (id: string) => void;
  back: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  const [merging, merge] = useState(false);
  useEffect(() => heading.current?.focus(), []);
  const { kind } = item.reports[0];
  const Icon = kindIcons[kind];
  return (
    <>
      <Card className="flex flex-wrap items-center gap-3 p-4!">
        <Button
          variant="secondary"
          className="queue:hidden"
          aria-label="بازگشت به فهرست"
          onClick={back}
        >
          <ArrowRight size={18} aria-hidden="true" />
        </Button>
        <span className="grid size-9 flex-none place-items-center rounded-control bg-primary-soft text-primary max-queue:hidden">
          <Icon size={16} aria-hidden="true" />
        </span>
        <h2
          className="min-w-0 flex-1 text-base font-bold"
          ref={heading}
          tabIndex={-1}
        >
          {kindNames[kind]} · <bdi>{codesOf(item)}</bdi>
        </h2>
        <ItemStatusBadge status={item.status} />
        <Button
          variant="outline"
          aria-haspopup="dialog"
          onClick={() => merge(true)}
        >
          <Merge size={16} aria-hidden="true" />
          ادغام با گزارش دیگر
        </Button>
      </Card>
      <div className="grid min-w-0 content-start items-start gap-4 @2xl:grid-cols-[minmax(0,1fr)_18rem] @4xl:grid-cols-[minmax(0,1fr)_20rem] panes:min-h-0 panes:flex-1 panes:grid-rows-[minmax(0,1fr)] panes:items-stretch">
        <Card
          className="grid content-start gap-4 p-5! scrollbar-soft @2xl:order-last panes:overflow-y-auto"
          aria-label="جزئیات وسیله"
        >
          {item.reservation && (
            <>
              <ReservationDetails
                key={item.reservation.id}
                reservation={item.reservation}
                userId={userId}
                run={run}
                error={error}
                openCase={openCase}
              />
              <hr className="border-line" />
            </>
          )}
          <h2 className="flex items-center gap-2 text-base font-bold">
            <Info className="text-primary" size={18} aria-hidden="true" />
            جزئیات وسیله
          </h2>
          {item.reports.map((report) => (
            <ReportDetails
              key={report.id}
              report={report}
              edit={() => edit(report)}
            />
          ))}
          {item.past.length > 0 && (
            <>
              <hr className="border-line" />
              <h3 className="flex items-center gap-2 font-medium">
                <History
                  className="text-primary"
                  size={18}
                  aria-hidden="true"
                />
                رزروهای لغوشده
              </h3>
              <ul className="grid gap-2 text-sm" role="list">
                {item.past.map((past) => (
                  <li
                    key={past.id}
                    className="grid gap-1 rounded-control bg-canvas px-3 py-2"
                  >
                    <strong className="font-medium">
                      <bdi>{past.code}</bdi>
                    </strong>
                    <span className="wrap-anywhere" dir="auto">
                      {past.cancelReason}
                    </span>
                    <small className="text-muted">
                      <bdi>{past.endedBy}</bdi>
                      {past.endedAt && ` · ${formatTime(past.endedAt)}`}
                    </small>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Card>
        <Card
          className="grid content-start gap-4 p-5! scrollbar-soft panes:overflow-y-auto"
          aria-label="پرونده‌های مشابه"
        >
          <h2 className="flex items-center gap-2 text-base font-bold">
            <FolderSearch
              className="text-primary"
              size={18}
              aria-hidden="true"
            />
            پرونده‌های مشابه
          </h2>
          {item.matches.length ? (
            <ul className="grid gap-3" role="list">
              {item.matches.map((match) => (
                <MatchCard
                  key={match.id}
                  match={match}
                  item={item}
                  userId={userId}
                  run={run}
                  error={error}
                  openCase={openCase}
                />
              ))}
            </ul>
          ) : (
            <EmptyState Icon={FolderSearch} title="پروندهٔ مشابهی نیست.">
              <p>
                وقتی مسافری از همین ماشین گزارش بدهد، پرونده‌اش اینجا دیده
                می‌شود.
              </p>
            </EmptyState>
          )}
        </Card>
      </div>
      {merging && (
        <MergeDialog
          item={item}
          run={run}
          error={error}
          onClose={() => merge(false)}
        />
      )}
    </>
  );
}
