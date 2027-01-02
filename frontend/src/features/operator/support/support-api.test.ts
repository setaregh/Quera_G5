import { afterEach, expect, it, vi } from "vitest";
import type { Session } from "../../../shared/api";
import type { CaseDetail, ServerSummary } from "./server-case";
import { supportWorkflow } from "./support-api";
import {
  firstView,
  type Action,
  type CaseView,
} from "../../../shared/workflow";

const at = "2026-12-01T16:00:00Z";
const sara = { id: "a", full_name: "Sara" };
const amir = { id: "b", full_name: "Amir" };
const detail: CaseDetail = {
  id: "c",
  version: 1,
  tracking_code: "C-14",
  item_type: "earbuds",
  status: "in_progress",
  assigned_operator: sara,
  trip: {
    id: "t",
    ended_at: at,
    passenger: { id: "p", full_name: "Niloofar" },
    vehicle: {
      plate: "12",
      model: "Peugeot",
      color: "silver",
      driver_name: "Ali",
    },
  },
  messages: [
    {
      id: "m",
      sender_type: "passenger",
      content: "hello",
      status: "complete",
      created_at: at,
    },
  ],
  notes: [{ author: amir, content: "called", created_at: at }],
  reservations: [
    {
      status: "active",
      item: {
        id: "i",
        reports: [
          { tracking_code: "F-71", item_type: "earbuds" },
          { tracking_code: "F-82", item_type: "earbuds" },
        ],
      },
    },
  ],
  events: [
    {
      event_type: "handed_off",
      actor: amir,
      to_operator: sara,
      reason: null,
      created_at: at,
    },
  ],
};
const newSession = (): Session => ({
  token: "sample",
  expires: 0,
  user: { ...sara, username: "sara", role: "operator" },
});

function serve(details: () => CaseDetail | Promise<CaseDetail>, version = 1) {
  const state = { version };
  const fetch = vi.fn(async (path: string, _init?: RequestInit) =>
    Response.json(
      path.includes("/operators")
        ? [sara, amir]
        : path.includes("?")
          ? [{ id: "c", version: state.version }]
          : await details(),
    ),
  );
  vi.stubGlobal("fetch", fetch);
  return { fetch, state };
}
const detailCalls = (fetch: ReturnType<typeof serve>["fetch"]) =>
  fetch.mock.calls.filter(([path]) => path.endsWith("/cases/c")).length;

const read = (session: Session, view = firstView, open = "") =>
  supportWorkflow.read(session, view, open);

afterEach(() => vi.unstubAllGlobals());

it("shows a case of the server in the panel", async () => {
  serve(() => detail);
  const data = await read(newSession());
  if (data.role !== "operator") throw new Error("wrong role");
  expect(data.staff).toEqual([
    { id: "a", name: "Sara" },
    { id: "b", name: "Amir" },
  ]);
  const [found] = data.cases;
  expect(found).toMatchObject({
    code: "C-14",
    held: [
      {
        item: "i",
        codes: ["F-71", "F-82"],
        kind: "earbuds",
        status: "active",
      },
    ],
    passenger: "Niloofar",
    owner: { id: "a", name: "Sara" },
    notes: [{ author: "Amir", text: "called", at }],
    vehicle: { name: "Peugeot silver", plate: "12", driver: "Ali" },
  });
  expect(found.history[0]).toMatchObject({
    type: "handed_off",
    actor: "Amir",
    to: "Sara",
  });
});

it("loads a case again only after it changed", async () => {
  const { fetch, state } = serve(() => ({ ...detail, version: state.version }));
  const session = newSession();
  const first = await read(session);
  const second = await read(session);
  expect(detailCalls(fetch)).toBe(1);
  expect(second.revision).toBeGreaterThan(first.revision);
  state.version = 2;
  await read(session);
  expect(detailCalls(fetch)).toBe(2);
});

it("shows the new code of a reserved item that was merged", async () => {
  const [held] = detail.reservations;
  const [one] = held.item.reports;
  let reports = [one];
  serve(() => ({
    ...detail,
    reservations: [{ ...held, item: { ...held.item, reports } }],
  }));
  const session = newSession();
  await read(session, firstView, "c");
  reports = held.item.reports;
  const data = await read(session, firstView, "c");
  if (data.role !== "operator") throw new Error("wrong role");
  expect(data.cases[0].held[0].codes).toEqual(["F-71", "F-82"]);
});

it("keeps loading a reply that is still being written", async () => {
  const streaming = {
    ...detail,
    messages: [{ ...detail.messages[0], status: "streaming" as const }],
  };
  const { fetch } = serve(() => streaming);
  const session = newSession();
  await read(session);
  await read(session);
  expect(detailCalls(fetch)).toBe(2);
});

it("keeps the new operator when an older answer arrives last", async () => {
  let release = (_: CaseDetail) => {};
  const late = new Promise<CaseDetail>((resolve) => (release = resolve));
  const answers = [late, { ...detail, version: 2, assigned_operator: amir }];
  const { state } = serve(() => answers.shift()!);
  const session = newSession();

  const slow = read(session);
  await vi.waitFor(() => expect(answers).toHaveLength(1));
  state.version = 2;
  const fast = await read(session);
  release(detail);
  const last = await slow;

  expect(fast.cases[0].owner?.name).toBe("Amir");
  expect(last.cases[0].owner?.name).toBe("Amir");
  expect(last.revision).toBeGreaterThan(fast.revision);
});

it.each<[Action, string, object]>([
  [
    { type: "accept", ticket: "c", version: 1 },
    "accept",
    { client_action_id: "id" },
  ],
  [
    { type: "handoff", ticket: "c", version: 1, to: "b" },
    "hand-off",
    { client_action_id: "id", to_operator_id: "b" },
  ],
  [
    { type: "close", ticket: "c", version: 1, text: "lost" },
    "close",
    { client_action_id: "id", reason: "lost" },
  ],
  [
    { type: "note", ticket: "c", version: 1, text: "hi" },
    "notes",
    { client_note_id: "id", content: "hi" },
  ],
  [
    { type: "send", ticket: "c", version: 1, text: "hi" },
    "replies",
    { client_message_id: "id", content: "hi" },
  ],
  [
    { type: "reserve", ticket: "c", item: "i", reason: "same", seen: "m" },
    "reservations",
    {
      client_action_id: "id",
      item_id: "i",
      reserve_reason: "same",
      last_seen_message_id: "m",
    },
  ],
  [
    { type: "cancel", ticket: "c", reservation: "r", reason: "wrong" },
    "reservations/r/cancel",
    { client_action_id: "id", reason: "wrong" },
  ],
  [
    { type: "deliver", ticket: "c", reservation: "r" },
    "reservations/r/deliver",
    { client_action_id: "id" },
  ],
])("sends $type with the ID of the click", async (action, path, body) => {
  const { fetch } = serve(() => detail);
  await supportWorkflow.execute(newSession(), action, "id");
  const [url, init] = fetch.mock.calls[0];
  const base = path.startsWith("reservations") ? "" : "support/";
  expect(url).toBe(`/api/v1/${base}cases/c/${path}`);
  expect(init?.method).toBe("POST");
  expect(JSON.parse(String(init?.body))).toEqual(body);
});

it("says why the server refused", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json(
      { error: { code: "case_already_accepted" } },
      { status: 409 },
    ),
  );
  const action: Action = { type: "accept", ticket: "c", version: 1 };
  await expect(
    supportWorkflow.execute(newSession(), action, "id"),
  ).rejects.toThrow("کارشناس دیگری");
});

it("refuses an action that has no server route yet", async () => {
  const { fetch } = serve(() => detail);
  const action: Action = {
    type: "stop",
    ticket: "c",
    version: 1,
    message: "m",
  };
  await expect(
    supportWorkflow.execute(newSession(), action, "id"),
  ).rejects.toThrow("متصل نیست");
  expect(fetch).not.toHaveBeenCalled();
});

it("loads the details of many cases in small groups, once each", async () => {
  const ids = Array.from({ length: 20 }, (_, i) => `c${i}`);
  let open = 0;
  let most = 0;
  const loaded: string[] = [];
  vi.stubGlobal("fetch", async (path: string) => {
    if (path.includes("/operators")) return Response.json([]);
    if (path.includes("?"))
      return Response.json(ids.map((id) => ({ id, version: 1 })));
    const id = path.split("/").at(-1)!;
    loaded.push(id);
    most = Math.max(most, ++open);
    await new Promise((resolve) => setTimeout(resolve));
    open--;
    return Response.json({ ...detail, id });
  });
  const session = newSession();
  const [first] = await Promise.all([read(session), read(session)]);
  expect(first.cases).toHaveLength(20);
  expect(loaded.sort()).toEqual([...ids].sort());
  expect(most).toBeLessThanOrEqual(6);
});

function serveMany(total: number) {
  const lists: URLSearchParams[] = [];
  const loaded: string[] = [];
  const state = { total };
  vi.stubGlobal("fetch", async (path: string) => {
    if (path.includes("/operators")) return Response.json([]);
    if (path.endsWith("/summary")) return Response.json(null);
    const [url, query] = path.split("?");
    if (!query) {
      const id = url.split("/").at(-1)!;
      loaded.push(id);
      return Response.json({ ...detail, id });
    }
    const asked = new URLSearchParams(query);
    lists.push(asked);
    const offset = Number(asked.get("offset"));
    return Response.json(
      Array.from({ length: state.total }, (_, i) => ({
        id: `c${i}`,
        version: 1,
      })).slice(offset, offset + Number(asked.get("limit"))),
    );
  });
  return { lists, loaded, state };
}
const listOf = (data: Awaited<ReturnType<typeof read>>) =>
  data.role === "operator" ? data.list : undefined;

it("loads only the page on screen and the open case", async () => {
  const { loaded } = serveMany(45);
  const session = newSession();
  const first = await read(session);
  expect(listOf(first)).toMatchObject({ page: 1, more: true });
  expect(loaded).toHaveLength(20);

  const last = await read(session, { ...firstView, page: 3 }, "c0");
  expect(listOf(last)).toMatchObject({
    page: 3,
    more: false,
    ids: ["c40", "c41", "c42", "c43", "c44"],
  });
  expect(last.cases.map((c) => c.id)).toContain("c0");
  expect(last.cases).toHaveLength(6);
});

it("goes back a page when the last one becomes empty", async () => {
  const { state } = serveMany(21);
  const session = newSession();
  const view = { ...firstView, page: 2 };
  expect(listOf(await read(session, view))?.ids).toEqual(["c20"]);
  state.total = 20;
  expect(listOf(await read(session, view))).toMatchObject({
    page: 1,
    more: false,
  });
});

it("jumps to the last filled page from an address far behind it", async () => {
  const asked: string[] = [];
  vi.stubGlobal("fetch", async (path: string) => {
    if (!path.includes("?")) return Response.json([]);
    const query = new URLSearchParams(path.split("?")[1]);
    asked.push(query.get("offset")!);
    return Response.json(
      query.get("offset") === "40" ? [{ id: "c", version: 1 }] : [],
      { headers: { "X-Total-Count": "41" } },
    );
  });
  await read(newSession(), { ...firstView, page: 400 }).catch(() => undefined);
  expect(asked).toEqual(["7980", "40"]);
});

it.each([404, 422])(
  "keeps the list when the open case is unknown: %i",
  async (status) => {
    const { loaded } = serveMany(1);
    const serveList = fetch;
    vi.stubGlobal("fetch", async (path: string) =>
      path.includes("/cases/gone")
        ? Response.json({}, { status })
        : serveList(path),
    );
    const data = await read(newSession(), firstView, "gone");
    expect(data.missing).toBe("gone");
    expect(data.cases.map(({ id }) => id)).toEqual(loaded);
  },
);

it.each<[Partial<CaseView>, Record<string, string | null>]>([
  [{ queue: "mine" }, { list: "mine", tracking_code: null, item_type: null }],
  [{ code: " ۱۷ " }, { list: null, tracking_code: "۱۷" }],
  [{ kind: "bag" }, { list: "waiting", item_type: "bag" }],
])("asks the server for the chosen cases: %o", async (view, expected) => {
  const { lists } = serveMany(1);
  await read(newSession(), { ...firstView, ...view });
  for (const [name, value] of Object.entries(expected))
    expect(lists[0].get(name)).toBe(value);
});

it("reads how many cases match on all pages", async () => {
  vi.stubGlobal("fetch", async (path: string) =>
    path.includes("?")
      ? Response.json([], { headers: { "X-Total-Count": "45" } })
      : Response.json([]),
  );
  expect(await read(newSession())).toMatchObject({ list: { total: 45 } });
});

const serverSummary: ServerSummary = {
  id: "s1",
  status: "draft",
  is_outdated: false,
  item_details: "black case",
  open_points: null,
  next_question: "any mark?",
  reviewed_by: null,
  reviewed_at: null,
  last_approved: null,
};
function serveSummary(answer: (path: string, init?: RequestInit) => unknown) {
  const asked: string[] = [];
  const fetch = vi.fn(async (path: string, init?: RequestInit) => {
    if (path.includes("/operators")) return Response.json([]);
    if (path.includes("?")) return Response.json([{ id: "c", version: 1 }]);
    if (!path.includes("/summar")) return Response.json(detail);
    asked.push(path.replace("/api/v1/support/cases/", ""));
    return Response.json(await answer(path, init));
  });
  vi.stubGlobal("fetch", fetch);
  return { fetch, asked };
}
const summaryOf = (data: Awaited<ReturnType<typeof read>>) =>
  data.role === "operator" ? data.cases[0].summary : undefined;

it("loads the summary of the open case only", async () => {
  const { asked } = serveSummary(() => serverSummary);
  const session = newSession();
  expect(summaryOf(await read(session))).toBeUndefined();
  expect(asked).toEqual([]);
  expect(summaryOf(await read(session, firstView, "c"))).toEqual({
    id: "s1",
    status: "draft",
    stale: false,
    text: { details: "black case", points: "", question: "any mark?" },
    reviewer: undefined,
    reviewedAt: undefined,
    lastApproved: undefined,
  });
  expect(asked).toEqual(["c/summary"]);
});

it("reads the approved summary behind a newer one", async () => {
  const last_approved = {
    ...serverSummary,
    id: "s0",
    status: "approved" as const,
    reviewed_by: amir,
    reviewed_at: at,
  };
  serveSummary(() => ({ ...serverSummary, status: "failed", last_approved }));
  const found = summaryOf(await read(newSession(), firstView, "c"));
  expect(found).toMatchObject({
    status: "failed",
    lastApproved: { id: "s0", status: "approved", reviewer: "Amir" },
  });
});

it("knows when a case has no summary", async () => {
  serveSummary(() => null);
  expect(summaryOf(await read(newSession(), firstView, "c"))).toBeNull();
});

const change = { ticket: "c", version: 1, summary: "s1" };
const text = { details: "navy", points: "none", question: "mark?" };
it.each<[Action, string, object?]>([
  [{ type: "summarize", ticket: "c", version: 1 }, "c/summaries"],
  [
    { ...change, type: "approve", text },
    "c/summaries/s1/approve",
    { item_details: "navy", open_points: "none", next_question: "mark?" },
  ],
  [{ ...change, type: "reject" }, "c/summaries/s1/reject"],
])("sends $type for a summary", async (action, path, body) => {
  const { fetch, asked } = serveSummary(() => serverSummary);
  await supportWorkflow.execute(newSession(), action, "id");
  expect(asked).toEqual([path]);
  const init = fetch.mock.calls[0][1];
  expect(init?.method).toBe("POST");
  expect(init?.body && JSON.parse(String(init.body))).toEqual(body);
});

it("keeps an approved summary when an older answer arrives last", async () => {
  let release = (_: ServerSummary) => {};
  const late = new Promise<ServerSummary>((resolve) => (release = resolve));
  const approved = { ...serverSummary, status: "approved" as const };
  const { asked } = serveSummary((_, init) =>
    init?.method === "POST" ? approved : late,
  );
  const session = newSession();
  const slow = read(session, firstView, "c");
  await vi.waitFor(() => expect(asked).toHaveLength(1));
  await supportWorkflow.execute(
    session,
    { ...change, type: "approve", text },
    "id",
  );
  release(serverSummary);
  expect(summaryOf(await slow)?.status).toBe("approved");
});
