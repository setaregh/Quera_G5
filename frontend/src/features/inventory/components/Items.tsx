import { EmptyPane } from "@/components/EmptyPane";
import { PendingPane } from "@/components/PendingPane";
import { RetryAlert } from "@/components/RetryAlert";
import { useQueryClient } from "@tanstack/react-query";
import { PackageSearch } from "lucide-react";
import { SplitView } from "@/components/SplitView";
import { Alert } from "@/components/ui/alert";
import { useSession } from "@/features/auth/hooks/useSession";
import { inventoryKeys } from "@/features/inventory/constants/query-keys";
import { useItem } from "@/features/inventory/hooks/useItem";
import { useItemList } from "@/features/inventory/hooks/useItemList";
import type {
  Reported,
  RunInventoryAction,
} from "@/features/inventory/types/item-action";
import {
  itemViewHref,
  itemViewOf,
  openedItem,
} from "@/features/inventory/utils/item-address";
import { useReadError } from "@/hooks/useReadError";
import { useSaving } from "@/hooks/useSaving";
import { go, goBack, useAddress } from "@/lib/address";
import { ItemList } from "./ItemList";
import { ItemPage } from "./ItemPage";
import { ReportEditor } from "./ReportEditor";

export function Items({
  run,
  actionError,
  reported,
  clearReported,
  openCase,
}: {
  run: RunInventoryAction;
  actionError: string;
  reported?: Reported;
  clearReported: () => void;
  openCase: (id: string) => void;
}) {
  const { user } = useSession();
  const client = useQueryClient();
  const saving = useSaving();
  const { path, query } = useAddress();
  const view = itemViewOf(query);
  const { adding, item: selected, editedReport } = openedItem(path);
  const list = useItemList(view);
  const opened = useItem(selected);
  const listError = useReadError(list);
  const itemError = useReadError(opened);
  const item = opened.data ?? undefined;
  const retry = () =>
    void client.invalidateQueries({ queryKey: inventoryKeys.all });
  const hrefOf = (...parts: string[]) =>
    itemViewHref(["items", ...parts], view);
  const close = () => goBack(hrefOf());
  const report = item?.reports.find(({ id }) => id === editedReport);
  const leaveReport = () => goBack(hrefOf(selected));
  return (
    <SplitView
      showDetail={Boolean(adding || selected)}
      list={
        <ItemList
          list={list.data}
          view={view}
          changeView={(next) =>
            go(itemViewHref(path, next), {
              replace: next.code !== view.code || next.vehicle !== view.vehicle,
            })
          }
          selected={item?.id ?? selected}
          open={(id) => {
            clearReported();
            go(hrefOf(id));
          }}
          add={() => go(hrefOf("new"))}
          error={listError}
          retry={retry}
        />
      }
    >
      {adding ? (
        <ReportEditor
          key="new"
          saving={saving}
          error={actionError}
          save={(fields) => run({ type: "report", fields })}
          close={close}
        />
      ) : item && report ? (
        <ReportEditor
          key={report.id}
          report={report}
          itemVersion={item.version}
          saving={saving}
          error={actionError}
          save={async (fields, itemVersion) => {
            const saved = await run({
              type: "edit",
              report: report.id,
              itemVersion,
              fields,
            });
            if (saved) leaveReport();
            return saved;
          }}
          close={leaveReport}
        />
      ) : item ? (
        <>
          {itemError && (
            <div className={listError ? "queue:hidden" : ""}>
              <RetryAlert error={itemError} retry={retry} />
            </div>
          )}
          {reported?.item === selected && (
            <Alert variant="success">
              گزارش راننده ثبت شد. کد پیگیری: <bdi>{reported.code}</bdi>
            </Alert>
          )}
          <ItemPage
            key={item.id}
            item={item}
            userId={user.id}
            run={run}
            error={actionError}
            edit={(chosen) => go(hrefOf(selected, "edit", chosen.id))}
            openCase={openCase}
            back={close}
          />
        </>
      ) : selected ? (
        <PendingPane
          missing={opened.data === null}
          missingTitle="این وسیله پیدا نشد."
          error={itemError}
          retry={retry}
          back={close}
        />
      ) : (
        <EmptyPane Icon={PackageSearch} title="وسیله‌ای انتخاب نشده است.">
          <p>
            برای دیدن جزئیات و پرونده‌های مشابه، یک وسیله را از فهرست انتخاب
            کنید.
          </p>
        </EmptyPane>
      )}
    </SplitView>
  );
}
