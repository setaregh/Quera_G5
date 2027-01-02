import { afterEach, expect, it, vi } from "vitest";
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { changeReservation } from "@/features/inventory/api/reservation-api";
import type { ReservationAction } from "@/features/inventory/types/item-action";
import { changeSummary } from "@/features/support/api/summary-api";
import {
  changeCase,
  getCase,
  listCases,
  listOperators,
} from "@/features/support/api/support-api";
import { firstView } from "@/features/support/constants/case-list";
import { useCase } from "@/features/support/hooks/useCase";
import { useCaseList } from "@/features/support/hooks/useCaseList";
import { useSummary } from "@/features/support/hooks/useSummary";
import { useSupportActions } from "@/features/support/hooks/useSupportActions";
import type { CaseView } from "@/features/support/types/case-list";
import type {
  CaseAction,
  SummaryAction,
} from "@/features/support/types/support-action";
import { toSummary } from "@/features/support/utils/to-summary";
import { operatorUser, SignedIn } from "@/tests/SignedIn";
import {
  amir,
  at,
  fakeSupportServer,
  serverCase,
  serverSummary,
} from "./fake-support-server";

const wrapper = ({ children }: { children: ReactNode }) => (
  <SignedIn user={operatorUser}>{children}</SignedIn>
);
const slow = { timeout: 3000 };

function serve(...cases: Parameters<typeof fakeSupportServer>) {
  const server = fakeSupportServer(...cases);
  const fetch = vi.fn(async (path: string, init?: RequestInit) => {
    const found = server.answer(path, init);
    if (!found) throw new Error(`unexpected request: ${path}`);
    return found;
  });
  vi.stubGlobal("fetch", fetch);
  return { ...server, fetch };
}

const answerWith = (answer: () => unknown) => {
  const fetch = vi.fn(async (_path: string, _init?: RequestInit) =>
    Response.json(await answer()),
  );
  vi.stubGlobal("fetch", fetch);
  return fetch;
};

const waitingCases = (count: number) =>
  Array.from({ length: count }, (_, i) =>
    serverCase({ id: `c${i}`, tracking_code: `C-${i}`, status: "waiting" }),
  );

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows a case of the server in the panel", async () => {
  serve();
  expect(await listOperators("sample")).toEqual([
    { id: "a", name: "Sara" },
    { id: "b", name: "Amir" },
  ]);
  const found = await getCase("sample", "c");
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

it("draws a page of the list with one request and without case details", async () => {
  const { state } = serve(waitingCases(45));
  const { result } = renderHook(() => useCaseList(firstView), { wrapper });
  await waitFor(() => expect(result.current.data).toBeDefined());
  expect(state.asked).toEqual(["cases?limit=21&offset=0&list=waiting"]);
  expect(result.current.data).toMatchObject({ page: 1, more: true, total: 45 });
  expect(result.current.data?.cases).toHaveLength(20);
  expect(result.current.data?.cases[0]).toMatchObject({
    code: "C-0",
    passenger: "Niloofar",
    listedAt: at,
    loading: true,
  });

  const last = await listCases("sample", { ...firstView, page: 3 });
  expect(last).toMatchObject({ page: 3, more: false });
  expect(last.cases.map(({ id }) => id)).toEqual([
    "c40",
    "c41",
    "c42",
    "c43",
    "c44",
  ]);
});

it("shows the new code of a reserved item that was merged", async () => {
  const merged = serverCase();
  const [held] = merged.reservations;
  const [one] = held.item.reports;
  const single = { ...held, item: { ...held.item, reports: [one] } };
  const { state } = serve([serverCase({ reservations: [single] })]);
  const { result } = renderHook(() => useCase("c"), { wrapper });
  await waitFor(() =>
    expect(result.current.data?.held[0].codes).toEqual(["F-71"]),
  );
  state.cases = [merged];
  await waitFor(
    () => expect(result.current.data?.held[0].codes).toEqual(["F-71", "F-82"]),
    slow,
  );
});

it("keeps loading a reply that is still being written", async () => {
  const [message] = serverCase().messages;
  const written = (content: string) =>
    serverCase({ messages: [{ ...message, content, status: "streaming" }] });
  const { state } = serve([written("he")]);
  const { result } = renderHook(() => useCase("c"), { wrapper });
  const text = () => result.current.data?.messages[0].content;
  await waitFor(() => expect(text()).toBe("he"));
  state.cases = [written("hello")];
  await waitFor(() => expect(text()).toBe("hello"), slow);
});

it("keeps the new operator when an older answer arrives last", async () => {
  const { state, fetch } = serve([
    serverCase({ version: 2, assigned_operator: amir }),
  ]);
  const { result } = renderHook(() => useCase("c"), { wrapper });
  await waitFor(() => expect(result.current.data?.owner?.name).toBe("Amir"));
  state.cases = [serverCase()];
  const before = fetch.mock.calls.length;
  await waitFor(
    () => expect(fetch.mock.calls.length).toBeGreaterThan(before + 1),
    slow,
  );
  expect(result.current.data?.owner?.name).toBe("Amir");
});

it.each<[CaseAction, string, object]>([
  [{ type: "accept", ticket: "c" }, "accept", { client_action_id: "id" }],
  [
    { type: "handoff", ticket: "c", to: "b" },
    "hand-off",
    { client_action_id: "id", to_operator_id: "b" },
  ],
  [
    { type: "close", ticket: "c", text: "lost" },
    "close",
    { client_action_id: "id", reason: "lost" },
  ],
  [
    { type: "note", ticket: "c", text: "hi" },
    "notes",
    { client_note_id: "id", content: "hi" },
  ],
  [
    { type: "send", ticket: "c", text: "hi" },
    "replies",
    { client_message_id: "id", content: "hi" },
  ],
])("sends $type with the ID of the click", async (action, path, body) => {
  const fetch = answerWith(() => ({}));
  await changeCase("sample", action, "id");
  const [url, init] = fetch.mock.calls[0];
  expect(url).toBe(`/api/v1/support/cases/c/${path}`);
  expect(init?.method).toBe("POST");
  expect(JSON.parse(String(init?.body))).toEqual(body);
});

it.each<[ReservationAction, string, object]>([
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
  const fetch = answerWith(() => ({}));
  await changeReservation("sample", action, "id");
  const [url, init] = fetch.mock.calls[0];
  expect(url).toBe(`/api/v1/cases/c/${path}`);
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
  await expect(
    changeCase("sample", { type: "accept", ticket: "c" }, "id"),
  ).rejects.toThrow("کارشناس دیگری");
});

it("goes back a page when the last one becomes empty", async () => {
  const { state } = serve(waitingCases(21));
  const view = { ...firstView, page: 2 };
  expect((await listCases("sample", view)).cases.map(({ id }) => id)).toEqual([
    "c20",
  ]);
  state.cases = waitingCases(20);
  expect(await listCases("sample", view)).toMatchObject({
    page: 1,
    more: false,
  });
});

it("jumps to the last filled page from an address far behind it", async () => {
  const { state } = serve(waitingCases(41));
  const found = await listCases("sample", { ...firstView, page: 400 });
  expect(found).toMatchObject({ page: 3, total: 41 });
  expect(
    state.asked.map((path) =>
      new URLSearchParams(path.split("?")[1]).get("offset"),
    ),
  ).toEqual(["7980", "40"]);
});

it.each([404, 422])(
  "keeps the list when the open case is unknown: %i",
  async (status) => {
    const { answer } = serve(waitingCases(1));
    vi.stubGlobal("fetch", async (path: string) =>
      path.includes("/cases/gone")
        ? Response.json({}, { status })
        : answer(path),
    );
    const { result } = renderHook(
      () => ({ list: useCaseList(firstView), opened: useCase("gone") }),
      { wrapper },
    );
    await waitFor(() => expect(result.current.opened.data).toBeNull());
    expect(result.current.opened.error).toBeNull();
    await waitFor(() =>
      expect(result.current.list.data?.cases).toHaveLength(1),
    );
  },
);

it.each<[Partial<CaseView>, Record<string, string | null>]>([
  [{ queue: "mine" }, { list: "mine", tracking_code: null, item_type: null }],
  [{ code: " ۱۷ " }, { list: null, tracking_code: "۱۷" }],
  [{ kind: "bag" }, { list: "waiting", item_type: "bag" }],
])("asks the server for the chosen cases: %o", async (view, expected) => {
  const { state } = serve();
  await listCases("sample", { ...firstView, ...view });
  const asked = new URLSearchParams(state.asked[0].split("?")[1]);
  for (const [name, value] of Object.entries(expected))
    expect(asked.get(name)).toBe(value);
});

it("loads the summary of the open case only", async () => {
  const { state } = serve();
  state.summary = serverSummary();
  const { result, rerender } = renderHook(({ id }) => useSummary(id), {
    wrapper,
    initialProps: { id: "" },
  });
  expect(state.asked).toEqual([]);
  expect(result.current.data).toBeUndefined();
  rerender({ id: "c" });
  await waitFor(() => expect(result.current.data).toBeDefined());
  expect(result.current.data).toEqual({
    id: "s1",
    status: "draft",
    stale: false,
    text: { details: "black case", points: "", question: "any mark?" },
    reviewer: undefined,
    reviewedAt: undefined,
    lastApproved: undefined,
  });
  expect(state.asked).toEqual(["cases/c/summary"]);
});

it("reads the approved summary behind a newer one", () => {
  const last_approved = serverSummary({
    id: "s0",
    status: "approved",
    reviewed_by: amir,
    reviewed_at: at,
  });
  expect(
    toSummary(serverSummary({ status: "failed", last_approved })),
  ).toMatchObject({
    status: "failed",
    lastApproved: { id: "s0", status: "approved", reviewer: "Amir" },
  });
});

it("knows when a case has no summary", async () => {
  serve();
  const { result } = renderHook(() => useSummary("c"), { wrapper });
  await waitFor(() => expect(result.current.data).toBeNull());
});

const text = { details: "navy", points: "none", question: "mark?" };
it.each<[SummaryAction, string, object?]>([
  [{ type: "summarize", ticket: "c" }, "summaries"],
  [
    { type: "approve", ticket: "c", summary: "s1", text },
    "summaries/s1/approve",
    { item_details: "navy", open_points: "none", next_question: "mark?" },
  ],
  [{ type: "reject", ticket: "c", summary: "s1" }, "summaries/s1/reject"],
])("sends $type for a summary", async (action, path, body) => {
  const fetch = answerWith(serverSummary);
  await changeSummary("sample", action);
  const [url, init] = fetch.mock.calls[0];
  expect(url).toBe(`/api/v1/support/cases/c/${path}`);
  expect(init?.method).toBe("POST");
  expect(init?.body && JSON.parse(String(init.body))).toEqual(body);
});

it("keeps an approved summary when an older answer arrives last", async () => {
  let release = (_: Response) => {};
  const late = new Promise<Response>((resolve) => (release = resolve));
  const approved = serverSummary({ status: "approved" });
  let reads = 0;
  vi.stubGlobal("fetch", async (_: string, init?: RequestInit) => {
    if (init?.method === "POST") return Response.json(approved);
    return ++reads === 1 ? late : new Promise<Response>(() => {});
  });
  const { result } = renderHook(
    () => ({ summary: useSummary("c"), actions: useSupportActions() }),
    { wrapper },
  );
  await waitFor(() => expect(reads).toBe(1));
  await act(() =>
    result.current.actions.run({
      type: "approve",
      ticket: "c",
      summary: "s1",
      text,
    }),
  );
  await act(async () => {
    release(Response.json(serverSummary()));
    await late;
  });
  await waitFor(() => expect(reads).toBe(2));
  expect(result.current.summary.data?.status).toBe("approved");
});
