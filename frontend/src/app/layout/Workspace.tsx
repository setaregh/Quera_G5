import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { FolderOpen, PackageSearch } from "lucide-react";
import type { Session } from "../../shared/api";
import type { Run, Workflow } from "../../shared/workflow";
import { AppHeader } from "./AppHeader";
import { MenuItem } from "./MenuItem";
import { Items } from "../../features/operator/inventory/Items";
import { Support } from "../../features/operator/support/Support";
import { Trips } from "../../features/trips/Trips";
import { Button, InlineAlert, Spinner } from "../../design-system";
import { useWorkspace } from "../hooks/useWorkspace";

export function Workspace({
  session,
  gateway,
  expire,
  onSignOut,
}: {
  session: Session;
  gateway?: Workflow;
  expire: () => void;
  onSignOut: () => void;
}) {
  const { user } = session;
  const [inventory, show] = useState(false);
  const noItems = gateway?.missing?.includes("items");
  const operatorSupport = user.role === "operator" && !inventory;
  const {
    snapshot: data,
    reportCode,
    currentTicket: current,
    selectedTicket: ticket,
    readError: error,
    actionError: issue,
    saving,
    caseView,
    setCaseView,
    refresh,
    run: execute,
    openTicket,
  } = useWorkspace({ session, gateway, expire });

  const main = useRef<HTMLElement>(null);
  const actionFocus = useRef<HTMLElement | null>(null);
  const view = inventory
    ? "inventory"
    : current
      ? `case:${current.id}`
      : "overview";
  const previousView = useRef(view);
  useLayoutEffect(() => {
    if (previousView.current !== view) {
      const returnToQueue =
        view === "overview" && previousView.current.startsWith("case:");
      const heading = main.current?.querySelector<HTMLElement>(
        view.startsWith("case:") ? "[data-case-heading]" : "h1",
      );
      const row = returnToQueue
        ? main.current?.querySelector<HTMLElement>("[data-queue-return-focus]")
        : undefined;
      (row ?? heading)?.focus();
      previousView.current = view;
    }
  }, [view]);

  useEffect(() => {
    if (saving || !actionFocus.current) return;
    const previous = actionFocus.current;
    actionFocus.current = null;
    if (document.activeElement !== document.body) return;
    if (previous.isConnected && !previous.matches(":disabled")) {
      previous.focus();
    } else {
      main.current
        ?.querySelector<HTMLElement>("[data-case-heading], h1")
        ?.focus();
    }
  }, [saving]);

  const run: Run = (action) => {
    const focused = document.activeElement;
    if (
      !saving &&
      focused instanceof HTMLElement &&
      main.current?.contains(focused)
    ) {
      actionFocus.current = focused;
    }
    return execute(action);
  };
  const activity = saving ? (
    "در حال ثبت تغییرات…"
  ) : !operatorSupport && gateway && !data && !error ? (
    <Spinner label="در حال دریافت" />
  ) : (
    ""
  );

  const open = (id: string) => {
    openTicket(id);
    show(false);
  };
  return (
    <>
      <AppHeader name={user.full_name} onSignOut={onSignOut}>
        {user.role === "operator" && (
          <nav
            className="flex gap-1 max-queue:order-last max-queue:w-full max-queue:*:flex-1"
            aria-label="بخش‌های پنل"
          >
            <MenuItem
              Icon={FolderOpen}
              label="پرونده‌ها"
              current={!inventory}
              onClick={() => show(false)}
            />
            <MenuItem
              Icon={PackageSearch}
              label="وسایل پیداشده"
              current={inventory}
              onClick={() => show(true)}
            />
          </nav>
        )}
      </AppHeader>
      <main
        className="mx-auto grid w-[min(86rem,calc(100%_-_clamp(2rem,6vw,5rem)))] content-start gap-5 py-6"
        id="main-content"
        ref={main}
        tabIndex={-1}
      >
        {!operatorSupport && !gateway && (
          <InlineAlert tone="warning">
            سرویس پرونده‌ها و وسایل هنوز متصل نیست. امکان ثبت تغییرات وجود
            ندارد.
          </InlineAlert>
        )}
        {inventory && noItems && (
          <InlineAlert tone="warning">
            ثبت گزارش راننده فعال است. فهرست و ویرایش وسایل هنوز در دسترس نیست.
          </InlineAlert>
        )}
        <p
          role="status"
          className={activity && inventory ? undefined : "sr-only"}
        >
          {activity}
        </p>
        {!operatorSupport && error && (
          <div className="flex flex-wrap items-center gap-3">
            <InlineAlert>{error}</InlineAlert>
            <Button onClick={refresh}>تلاش دوباره</Button>
          </div>
        )}
        {inventory && issue && <InlineAlert>{issue}</InlineAlert>}
        <fieldset disabled={saving} className="min-w-0">
          <legend className="sr-only">محتوای بخش جاری</legend>
          {user.role === "passenger" ? (
            <Trips
              session={session}
              data={data?.role === "passenger" ? data : undefined}
              view={caseView}
              changeView={setCaseView}
              current={current}
              actionError={issue}
              open={open}
              run={run}
              expire={expire}
            />
          ) : inventory ? (
            <Items
              lookup={gateway ? { token: session.token, expire } : undefined}
              reportCode={reportCode}
              data={data?.role === "operator" && !noItems ? data : undefined}
              user={user}
              run={run}
              open={open}
            />
          ) : (
            <Support
              missing={gateway?.missing}
              data={data?.role === "operator" ? data : undefined}
              user={user}
              run={run}
              open={open}
              selected={ticket}
              view={caseView}
              changeView={setCaseView}
              connected={Boolean(gateway)}
              readError={error}
              actionError={issue}
              retry={refresh}
            />
          )}
        </fieldset>
      </main>
    </>
  );
}
