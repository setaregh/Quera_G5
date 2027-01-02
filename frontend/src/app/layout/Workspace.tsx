import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { FolderOpen, PackageSearch } from "lucide-react";
import type { Session } from "../../shared/api";
import {
  firstView,
  type CaseView,
  type Run,
  type Workflow,
} from "../../shared/workflow";
import { AppHeader } from "./AppHeader";
import { MenuItem } from "./MenuItem";
import { Items } from "../../features/operator/inventory/Items";
import { Support } from "../../features/operator/support/Support";
import {
  caseViewHref,
  caseViewOf,
} from "../../features/operator/support/case-address";
import { Trips } from "../../features/trips/Trips";
import { go, goBack, useAddress } from "../../shared/address";
import { Button, InlineAlert, Spinner } from "../../design-system";
import { useWorkspace } from "../hooks/useWorkspace";

const sections = {
  operator: ["cases", "items"],
  passenger: ["cases", "trips"],
};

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
  const { href, path, query } = useAddress();
  const section = sections[user.role].includes(path[0]) ? path[0] : "";
  const inventory = section === "items";
  const ticket = section === "cases" ? (path[1] ?? "") : "";
  const address = inventory ? firstView : caseViewOf(query);
  const { queue, code, kind, page } = address;
  const caseView = useMemo(
    () => ({ queue, code, kind, page }),
    [queue, code, kind, page],
  );
  const operatorSupport = user.role === "operator" && !inventory;
  const {
    snapshot: data,
    reported,
    clearReported,
    currentTicket: current,
    readError: error,
    actionError: issue,
    saving,
    refresh,
    run: execute,
  } = useWorkspace({
    session,
    gateway,
    expire,
    selectedTicket: ticket,
    caseView,
    onSaved: (saved) => {
      if (saved.ticket) go(`/cases/${saved.ticket}`, { replace: true });
      if (saved.reported)
        go(`/items/${saved.reported.item}`, { replace: true });
    },
  });

  useEffect(() => {
    if (!section) go("/cases", { replace: true });
  }, [section]);

  const visited = useRef({ cases: "/cases", items: "/items" });
  useEffect(() => {
    visited.current[inventory ? "items" : "cases"] = href;
  }, [inventory, href]);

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
  ) : user.role === "passenger" && gateway && !data && !error ? (
    <Spinner label="در حال دریافت" />
  ) : (
    ""
  );

  const openIn = (target: "cases" | "items", id: string) => {
    const [, search] = visited.current[target].split("?");
    go(`/${target}/${id}${search ? `?${search}` : ""}`);
  };
  const openCase = (id: string) => {
    if (id) openIn("cases", id);
    else goBack(caseViewHref(["cases"], caseView));
  };
  const openItem = (id: string) => {
    clearReported();
    openIn("items", id);
  };
  const changeView = (next: CaseView) =>
    go(caseViewHref(ticket ? ["cases", ticket] : ["cases"], next), {
      replace: next.code !== caseView.code,
    });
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
              onClick={() => go(visited.current.cases)}
            />
            <MenuItem
              Icon={PackageSearch}
              label="وسایل پیداشده"
              current={inventory}
              onClick={() => go(visited.current.items)}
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
        <p
          role="status"
          className={activity && inventory ? undefined : "sr-only"}
        >
          {activity}
        </p>
        {user.role === "passenger" && error && (
          <div className="flex flex-wrap items-center gap-3">
            <InlineAlert>{error}</InlineAlert>
            <Button onClick={refresh}>تلاش دوباره</Button>
          </div>
        )}
        <fieldset disabled={saving} className="min-w-0">
          <legend className="sr-only">محتوای بخش جاری</legend>
          {user.role === "passenger" ? (
            <Trips
              session={session}
              data={data?.role === "passenger" ? data : undefined}
              view={caseView}
              current={current}
              actionError={issue}
              run={run}
              expire={expire}
            />
          ) : inventory ? (
            <Items
              session={session}
              expire={expire}
              run={run}
              openCase={openCase}
              reported={reported}
              clearReported={clearReported}
              saving={saving}
              actionError={issue}
            />
          ) : (
            <Support
              openItem={openItem}
              data={data?.role === "operator" ? data : undefined}
              user={user}
              run={run}
              open={openCase}
              selected={ticket}
              view={caseView}
              changeView={changeView}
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
