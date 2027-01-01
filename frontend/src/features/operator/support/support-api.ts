import {
  HttpError,
  request,
  requestPage,
  type Session,
} from "../../../shared/api";
import {
  CASES_PER_PAGE,
  type Action,
  type CasePage,
  type CaseView,
  type ChatSummary,
  type StaffCase,
  type Workflow,
} from "../../../shared/workflow";
import { isOlder } from "../../cases/isOlder";
import {
  toStaffCase,
  toSummary,
  type CaseDetail,
  type CaseSummary,
  type Person,
  type ServerSummary,
} from "./server-case";

type Store = {
  cases: Map<string, StaffCase>;
  summaries: Map<string, { read: number; summary: ChatSummary | null }>;
  staff?: Person[];
  reads: number;
  newest?: { read: number; list: CasePage; open: string };
  loading: Map<string, Promise<void>>;
  active: number;
  waiting: (() => void)[];
};

const LAST_OFFSET = 10_000;
const DETAILS_AT_ONCE = 6;
const stores = new WeakMap<Session, Store>();
let revision = 0;

function storeOf(session: Session): Store {
  const store = stores.get(session) ?? {
    cases: new Map(),
    summaries: new Map(),
    reads: 0,
    loading: new Map(),
    active: 0,
    waiting: [],
  };
  stores.set(session, store);
  return store;
}

const isStreaming = (c: StaffCase) =>
  c.messages.some((m) => m.status === "streaming");

function keepNewest(store: Store, next: StaffCase) {
  const old = store.cases.get(next.id);
  if (!old || !isOlder(next, old)) store.cases.set(next.id, next);
}

function keepSummary(
  store: Store,
  id: string,
  read: number,
  found: ServerSummary | null,
) {
  const shown = store.summaries.get(id);
  if (!shown || shown.read < read)
    store.summaries.set(id, { read, summary: found && toSummary(found) });
}

async function loadSummary(
  store: Store,
  token: string,
  id: string,
  read: number,
) {
  const path = `support/cases/${id}/summary`;
  const found = await request<ServerSummary | null>(path, token);
  keepSummary(store, id, read, found);
}

async function changeSummary(
  session: Session,
  action: Extract<Action, { type: "summarize" | "approve" | "reject" }>,
) {
  const path = `support/cases/${action.ticket}/summaries`;
  const changed = await request<ServerSummary>(
    action.type === "summarize"
      ? path
      : `${path}/${action.summary}/${action.type}`,
    session.token,
    action.type === "approve"
      ? {
          item_details: action.text.details,
          open_points: action.text.points,
          next_question: action.text.question,
        }
      : undefined,
    "POST",
  );
  const store = storeOf(session);
  keepSummary(store, action.ticket, ++store.reads, changed);
}

async function listCases(token: string, view: CaseView, page: number) {
  const offset = (page - 1) * CASES_PER_PAGE;
  const query = new URLSearchParams({
    limit: String(CASES_PER_PAGE + 1),
    offset: String(offset),
  });
  const code = view.code.trim();
  if (code) query.set("tracking_code", code);
  else query.set("list", view.queue);
  if (view.kind) query.set("item_type", view.kind);
  const { rows: found, total } = await requestPage<CaseSummary>(
    `support/cases?${query}`,
    token,
  );
  return {
    page,
    total,
    summaries: found.slice(0, CASES_PER_PAGE),
    more:
      found.length > CASES_PER_PAGE && offset + CASES_PER_PAGE <= LAST_OFFSET,
  };
}

async function listLastFilledPage(token: string, view: CaseView) {
  let found = await listCases(token, view, view.page);
  while (!found.summaries.length && found.page > 1)
    found = await listCases(token, view, found.page - 1);
  return found;
}

async function takeTurn(store: Store) {
  if (store.active < DETAILS_AT_ONCE) store.active++;
  else await new Promise<void>((resolve) => store.waiting.push(resolve));
}

function endTurn(store: Store) {
  const next = store.waiting.shift();
  if (next) next();
  else store.active--;
}

async function fetchCase(store: Store, token: string, id: string) {
  await takeTurn(store);
  try {
    const detail = await request<CaseDetail>(`support/cases/${id}`, token);
    keepNewest(store, toStaffCase(detail));
  } finally {
    endTurn(store);
  }
}

function loadCase(store: Store, token: string, id: string, version?: number) {
  const key = `${id}:${version ?? "newest"}`;
  const running = store.loading.get(key);
  if (running) return running;
  const load = fetchCase(store, token, id).finally(() =>
    store.loading.delete(key),
  );
  store.loading.set(key, load);
  return load;
}

function requestFor(action: Action, id: string): [string, object] {
  switch (action.type) {
    case "accept":
      return ["accept", { client_action_id: id }];
    case "handoff":
      return ["hand-off", { client_action_id: id, to_operator_id: action.to }];
    case "close":
      return ["close", { client_action_id: id, reason: action.text }];
    case "note":
      return ["notes", { client_note_id: id, content: action.text }];
    case "send":
      return ["replies", { client_message_id: id, content: action.text }];
    default:
      throw new HttpError(501, "not_connected");
  }
}

export const supportWorkflow: Workflow = {
  missing: ["items"],
  async read(session, view, open) {
    const store = storeOf(session);
    const read = ++store.reads;
    const [{ summaries, page, more, total }, staff] = await Promise.all([
      listLastFilledPage(session.token, view),
      store.staff ?? request<Person[]>("support/operators", session.token),
      open && loadSummary(store, session.token, open, read),
    ]);
    store.staff = staff;
    const changed = summaries.filter(({ id, version }) => {
      const known = store.cases.get(id);
      return !known || known.version < version || isStreaming(known);
    });
    const ids = summaries.map(({ id }) => id);
    const loads = changed.map(({ id, version }) =>
      loadCase(store, session.token, id, version),
    );
    if (open && !ids.includes(open))
      loads.push(loadCase(store, session.token, open));
    await Promise.all(loads);
    if (!store.newest || store.newest.read < read)
      store.newest = { read, list: { view, page, ids, more, total }, open };
    const { list, open: opened } = store.newest;
    const shown = new Set(opened ? [...list.ids, opened] : list.ids);
    return {
      role: "operator",
      revision: ++revision,
      cases: [...shown].flatMap((id) => {
        const found = store.cases.get(id);
        if (!found) return [];
        return { ...found, summary: store.summaries.get(id)?.summary };
      }),
      list,
      items: [],
      staff: staff.map((p) => ({ id: p.id, name: p.full_name })),
    };
  },
  async execute(session, action, id) {
    if (action.type === "report" && !action.item && action.vehicleId) {
      const report = action.report;
      const receipt = await request<{ tracking_code: string }>(
        "driver-reports",
        session.token,
        {
          client_report_id: id,
          vehicle_id: action.vehicleId,
          item_type: report.kind,
          description: report.description.trim(),
          found_place: report.place.trim(),
          found_at: report.found,
          private_mark: report.mark.trim() || null,
        },
      );
      return { reportCode: receipt.tracking_code };
    }
    if (
      action.type === "summarize" ||
      action.type === "approve" ||
      action.type === "reject"
    ) {
      await changeSummary(session, action);
      return {};
    }
    const [path, body] = requestFor(action, id);
    if (!("ticket" in action)) throw new HttpError(501, "not_connected");
    await request(
      `support/cases/${action.ticket}/${path}`,
      session.token,
      body,
    );
    return {};
  },
};
