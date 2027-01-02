import { useMemo } from "react";
import { PackageSearch } from "lucide-react";
import {
  Button,
  EmptyState,
  InlineAlert,
  Spinner,
  SplitView,
} from "../../../design-system";
import { go, goBack, useAddress } from "../../../shared/address";
import type { Session } from "../../../shared/api";
import type { Reported, Run } from "../../../shared/workflow";
import { itemViewHref, itemViewOf, openedItem } from "./item-address";
import { ItemList } from "./ItemList";
import { ItemPage } from "./ItemPage";
import { ReportEditor } from "./ReportEditor";
import { useInventory } from "./useInventory";

const emptyPane =
  "flex-1 place-content-center rounded-panel border border-line bg-surface";

export function Items({
  session,
  expire,
  run,
  openCase,
  reported,
  clearReported,
  saving,
  actionError,
}: {
  session: Session;
  expire: () => void;
  run: Run;
  openCase: (id: string) => void;
  reported?: Reported;
  clearReported: () => void;
  saving: boolean;
  actionError: string;
}) {
  const { path, query } = useAddress();
  const { code, vehicle, kind, status, page } = itemViewOf(query);
  const view = useMemo(
    () => ({ code, vehicle, kind, status, page }),
    [code, vehicle, kind, status, page],
  );
  const { adding, item: selected, editedReport } = openedItem(path);
  const { list, item, missing, error, refresh } = useInventory({
    session,
    expire,
    view,
    selected,
    saving,
  });
  const hrefOf = (...opened: string[]) =>
    itemViewHref(["items", ...opened], view);
  const close = () => goBack(hrefOf());
  const report = item?.reports.find(({ id }) => id === editedReport);
  const leaveReport = () => goBack(hrefOf(selected));
  return (
    <SplitView
      showDetail={Boolean(adding || selected)}
      list={
        <ItemList
          list={list}
          view={view}
          changeView={(next) =>
            go(itemViewHref(path, next), {
              replace: next.code !== code || next.vehicle !== vehicle,
            })
          }
          selected={item?.id ?? selected}
          open={(id) => {
            clearReported();
            go(hrefOf(id));
          }}
          add={() => go(hrefOf("new"))}
          error={error}
          retry={() => void refresh()}
        />
      }
    >
      {adding ? (
        <ReportEditor
          key="new"
          saving={saving}
          lookup={{ token: session.token, expire }}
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
          lookup={{ token: session.token, expire }}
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
          {reported?.item === selected && (
            <InlineAlert tone="success">
              گزارش راننده ثبت شد. کد پیگیری: <bdi>{reported.code}</bdi>
            </InlineAlert>
          )}
          <ItemPage
            key={item.id}
            item={item}
            userId={session.user.id}
            token={session.token}
            run={run}
            error={actionError}
            edit={(chosen) => go(hrefOf(selected, "edit", chosen.id))}
            openCase={openCase}
            back={close}
          />
        </>
      ) : missing ? (
        <EmptyState
          Icon={PackageSearch}
          title="این وسیله پیدا نشد."
          className={emptyPane}
        >
          <Button variant="secondary" onClick={close}>
            بازگشت به فهرست
          </Button>
        </EmptyState>
      ) : selected ? (
        <div className={`grid min-h-40 place-items-center ${emptyPane}`}>
          <Spinner size={24} label="در حال دریافت" />
        </div>
      ) : (
        <EmptyState
          Icon={PackageSearch}
          title="وسیله‌ای انتخاب نشده است."
          className={emptyPane}
        >
          <p>
            برای دیدن جزئیات و پرونده‌های مشابه، یک وسیله را از فهرست انتخاب
            کنید.
          </p>
        </EmptyState>
      )}
    </SplitView>
  );
}
