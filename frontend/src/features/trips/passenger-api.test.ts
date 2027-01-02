import { afterEach, expect, it, vi } from "vitest";
import type { Session } from "../../shared/api";
import { firstView, type Action, type Snapshot } from "../../shared/workflow";
import {
  chatMessage,
  events,
  fakeChatServer,
  serverChat,
} from "./fakeChatServer";
import { passengerWorkflow } from "./passenger-api";

const newSession = (): Session => ({
  token: "sample",
  expires: 0,
  user: { id: "p", full_name: "Reza", username: "reza", role: "passenger" },
});
const read = (session: Session, open = "") =>
  passengerWorkflow.read(session, firstView, open);
const stream = (
  session: Session,
  show: (data: Snapshot) => void,
  signal = new AbortController().signal,
) => passengerWorkflow.stream!(session, "case-1", "r", signal, show);
const streaming = (content: string) =>
  serverChat({
    messages: [
      chatMessage("m1", "passenger", "blue bag"),
      chatMessage("r", "assistant", content, "streaming"),
    ],
  });
const textOf = (data: Snapshot) => data.cases[0].messages.at(-1)?.content;

function serve(...chats: Parameters<typeof fakeChatServer>) {
  const server = fakeChatServer(...chats);
  const fetch = vi.fn(async (path: string, init?: RequestInit) => {
    const found = server.answer(path, init);
    if (!found) throw new Error(`unexpected request: ${path}`);
    return found;
  });
  vi.stubGlobal("fetch", fetch);
  return { ...server, fetch };
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it("lists the cases and loads only the opened chat", async () => {
  const session = newSession();
  const other = serverChat({ id: "case-2", tracking_code: "C-102" });
  const { fetch } = serve([serverChat(), other]);
  const list = await read(session);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(list.cases.map((c) => [c.code, c.loading])).toEqual([
    ["C-101", true],
    ["C-102", true],
  ]);
  const opened = await read(session, "case-2");
  expect(opened.cases[1]).toMatchObject({ loading: false, kind: "bag" });
  expect(opened.cases[1].messages[0]).toMatchObject({ content: "blue bag" });
  expect(opened.revision).toBeGreaterThan(list.revision);
});

it("keeps the list when the opened case is unknown", async () => {
  const session = newSession();
  serve([serverChat()]);
  const data = await read(session, "gone");
  expect(data.missing).toBe("gone");
  expect(data.cases.map((c) => c.code)).toEqual(["C-101"]);
  expect((await read(session, "case-1")).missing).toBe("");
});

it("shows the operator who accepted the case", async () => {
  const session = newSession();
  const server = serve([serverChat({ status: "waiting" })]);
  await read(session, "case-1");
  server.change("case-1", {
    status: "in_progress",
    assigned_operator: { full_name: "Sara" },
  });
  const [shown] = (await read(session, "case-1")).cases;
  expect(shown).toMatchObject({
    status: "in_progress",
    owner: { name: "Sara" },
  });
});

it("keeps the newer chat when an older answer arrives last", async () => {
  const session = newSession();
  const server = serve([serverChat()]);
  const old = serverChat();
  server.change("case-1", {
    status: "in_progress",
    assigned_operator: { full_name: "Sara" },
  });
  await read(session, "case-1");
  vi.stubGlobal("fetch", async (path: string) =>
    Response.json(path.includes("/cases?") ? [old] : old),
  );
  expect((await read(session, "case-1")).cases[0].owner?.name).toBe("Sara");
});

it("saves a report with the ID of the click and asks the assistant", async () => {
  const { sent } = serve();
  const report: Action = { type: "open", trip: "t", kind: "bag", text: "bag" };
  const result = await passengerWorkflow.execute(newSession(), report, "id");
  expect(result.ticket).toBe("case-1");
  expect(sent).toEqual([
    {
      path: "cases",
      body: {
        trip_id: "t",
        item_type: "bag",
        summary: "bag",
        client_message_id: "id",
      },
    },
    { path: "cases/case-1/reply", body: undefined },
  ]);
});

it("keeps a saved report when the assistant cannot start", async () => {
  const server = fakeChatServer();
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) =>
    path.endsWith("/reply")
      ? Response.json({ error: { code: "busy" } }, { status: 503 })
      : server.answer(path, init),
  );
  const report: Action = { type: "open", trip: "t", kind: "bag", text: "bag" };
  await expect(
    passengerWorkflow.execute(newSession(), report, "id"),
  ).resolves.toMatchObject({
    ticket: "case-1",
    replyError: { status: 503 },
  });
});

it.each<[Action, string, object?]>([
  [
    { type: "send", ticket: "case-1", version: 1, text: "hi" },
    "messages",
    { client_message_id: "id", content: "hi" },
  ],
  [
    { type: "stop", ticket: "case-1", version: 1, message: "r" },
    "stop",
    undefined,
  ],
  [
    { type: "retry", ticket: "case-1", version: 1, message: "r" },
    "reply",
    undefined,
  ],
  [
    { type: "escalate", ticket: "case-1", version: 1 },
    "operator-request",
    { client_action_id: "id" },
  ],
])("sends $type to the server", async (action, path, body) => {
  const { sent } = serve([serverChat()]);
  await passengerWorkflow.execute(newSession(), action, "id");
  expect(sent).toEqual([{ path: `cases/case-1/${path}`, body }]);
});

it("continues a live answer after the text that is already shown", async () => {
  const session = newSession();
  const server = serve([streaming("سلام 👋")]);
  await read(session, "case-1");
  const shown: (string | undefined)[] = [];
  const headers: unknown[] = [];
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    if (!path.endsWith("/stream")) return server.answer(path, init);
    headers.push(init?.headers);
    server.change("case-1", {
      messages: [chatMessage("r", "assistant", "سلام 👋 خوبی؟")],
    });
    return events(
      ["delta", { content: " خوبی" }, "r:11"],
      ["delta", { content: "؟" }, "r:12"],
      ["done", { status: "complete" }],
    );
  });
  await stream(session, (data) => shown.push(textOf(data)));
  expect(headers[0]).toMatchObject({
    Authorization: "Bearer sample",
    "Last-Event-ID": "r:6",
  });
  expect(shown).toEqual(["سلام 👋 خوبی", "سلام 👋 خوبی؟", "سلام 👋 خوبی؟"]);
});

it("never shows less of an answer, private fields or a wrong order", async () => {
  const session = newSession();
  const longer = streaming("long");
  const server = serve([longer]);
  await read(session, "case-1");
  server.change("case-1", {
    version: 1,
    messages: [
      chatMessage("r", "assistant", "lo", "streaming", 2),
      chatMessage("m1", "passenger", "blue bag", "complete", 1),
    ],
  });
  expect(textOf(await read(session, "case-1"))).toBe("long");
  server.change("case-1", {
    messages: [
      chatMessage("r", "assistant", "long", "complete", 2),
      chatMessage("m1", "passenger", "blue bag", "complete", 1),
    ],
    ...{ notes: ["internal"] },
  });
  const [shown] = (await read(session, "case-1")).cases;
  expect(shown.messages.map((m) => m.content)).toEqual(["blue bag", "long"]);
  expect(shown).not.toHaveProperty("notes");
});

it("stops following when the session has expired", async () => {
  const session = newSession();
  serve([streaming("")]);
  await read(session, "case-1");
  vi.stubGlobal("fetch", async () =>
    Response.json({ error: {} }, { status: 401 }),
  );
  await expect(stream(session, vi.fn())).rejects.toMatchObject({ status: 401 });
});

it("loads one page of the cases at a time", async () => {
  const chats = Array.from({ length: 13 }, (_, i) =>
    serverChat({ id: `c${i}`, tracking_code: `C-${i}` }),
  );
  const { fetch } = serve(chats);
  const session = newSession();
  const first = await read(session);
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/cases?limit=11&offset=0",
    expect.anything(),
  );
  expect(first).toMatchObject({ list: { more: true } });
  expect(first.cases).toHaveLength(10);
  const second = await passengerWorkflow.read(
    session,
    { ...firstView, page: 2 },
    "c0",
  );
  expect(second).toMatchObject({
    list: { page: 2, more: false, ids: ["c10", "c11", "c12"] },
  });
  expect(second.cases.map(({ id }) => id)).toContain("c0");
});
