import { afterEach, expect, it, vi } from "vitest";
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import type { ChatAction } from "@/features/cases/types/chat-action";
import {
  changeChat,
  listCases,
  openCase,
} from "@/features/trips/api/passenger-api";
import { useChat } from "@/features/trips/hooks/useChat";
import { usePassengerActions } from "@/features/trips/hooks/usePassengerActions";
import { usePassengerCases } from "@/features/trips/hooks/usePassengerCases";
import { useReplyStream } from "@/features/trips/hooks/useReplyStream";
import type { OpenCaseAction } from "@/features/trips/types/passenger-action";
import { passengerUser, SignedIn } from "@/tests/SignedIn";
import {
  chatMessage,
  events,
  fakeChatServer,
  serverChat,
} from "./fake-chat-server";

const slow = { timeout: 3000 };
const streaming = (content: string) =>
  serverChat({
    messages: [
      chatMessage("m1", "passenger", "blue bag"),
      chatMessage("r", "assistant", content, "streaming"),
    ],
  });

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

function show<T>(hook: () => T, expire = vi.fn()) {
  const wrapper = ({ children }: { children: ReactNode }) => (
    <SignedIn user={passengerUser} expire={expire}>
      {children}
    </SignedIn>
  );
  return { ...renderHook(hook, { wrapper }), expire };
}

function useFollowedChat() {
  const chat = useChat("case-1");
  useReplyStream(chat.data);
  return chat.data;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("lists the cases and loads only the opened chat", async () => {
  const other = serverChat({ id: "case-2", tracking_code: "C-102" });
  const { fetch } = serve([serverChat(), other]);
  const list = show(() => usePassengerCases(1));
  await waitFor(() => expect(list.result.current.data).toBeDefined());
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(
    list.result.current.data?.cases.map((c) => [c.code, c.loading]),
  ).toEqual([
    ["C-101", true],
    ["C-102", true],
  ]);
  const chat = show(() => useChat("case-2"));
  await waitFor(() => expect(chat.result.current.data).toBeDefined());
  expect(chat.result.current.data).toMatchObject({
    loading: false,
    kind: "bag",
    messages: [{ content: "blue bag" }],
  });
});

it("keeps the list when the opened case is unknown", async () => {
  serve([serverChat()]);
  const { result } = show(() => ({
    list: usePassengerCases(1),
    chat: useChat("gone"),
  }));
  await waitFor(() => expect(result.current.chat.data).toBeNull());
  await waitFor(() =>
    expect(result.current.list.data?.cases.map((c) => c.code)).toEqual([
      "C-101",
    ]),
  );
});

it("shows the operator who accepted the case and never an older chat", async () => {
  const server = serve([serverChat({ status: "waiting" })]);
  const { result } = show(() => useChat("case-1"));
  await waitFor(() => expect(result.current.data?.status).toBe("waiting"));
  server.change("case-1", {
    status: "in_progress",
    assigned_operator: { full_name: "Sara" },
  });
  await waitFor(
    () =>
      expect(result.current.data).toMatchObject({
        status: "in_progress",
        owner: { name: "Sara" },
      }),
    slow,
  );
  const late = vi.fn(async () => Response.json(serverChat()));
  vi.stubGlobal("fetch", late);
  await waitFor(() => expect(late.mock.calls.length).toBeGreaterThan(1), slow);
  expect(result.current.data?.owner?.name).toBe("Sara");
});

const report: OpenCaseAction = {
  type: "open",
  trip: "t",
  kind: "bag",
  text: "bag",
};

it("saves a report with the ID of the click and asks the assistant", async () => {
  const { sent } = serve();
  const opened = await openCase("sample", report, "id");
  expect(opened).toEqual({ ticket: "case-1", replyFailed: false });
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
  const opened = vi.fn();
  const { result } = show(() => usePassengerActions("case-1", opened));
  await act(async () => expect(await result.current.run(report)).toBe(true));
  expect(opened).toHaveBeenCalledWith("case-1");
  await waitFor(() => expect(result.current.error).toContain("گزارش ثبت شد"));
});

it.each<[ChatAction, string, object?]>([
  [
    { type: "send", ticket: "case-1", text: "hi" },
    "messages",
    { client_message_id: "id", content: "hi" },
  ],
  [{ type: "stop", ticket: "case-1", message: "r" }, "stop", undefined],
  [{ type: "retry", ticket: "case-1", message: "r" }, "reply", undefined],
  [
    { type: "escalate", ticket: "case-1" },
    "operator-request",
    { client_action_id: "id" },
  ],
])("sends $type to the server", async (action, path, body) => {
  const { sent } = serve([serverChat()]);
  await changeChat("sample", action, "id");
  expect(sent).toEqual([{ path: `cases/case-1/${path}`, body }]);
});

it("continues a live answer after the text that is already shown", async () => {
  const server = fakeChatServer([streaming("سلام 👋")]);
  const headers: unknown[] = [];
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    if (!path.endsWith("/stream")) return server.answer(path, init);
    headers.push(init?.headers);
    return events(
      ["delta", { content: " خوبی" }, "r:11"],
      ["delta", { content: "؟" }, "r:12"],
      ["done", { status: "complete" }],
    );
  });
  const { result } = show(useFollowedChat);
  const answer = () => result.current?.messages.at(-1);
  await waitFor(() => expect(answer()?.status).toBe("complete"));
  expect(answer()?.content).toBe("سلام 👋 خوبی؟");
  expect(headers).toHaveLength(1);
  expect(headers[0]).toMatchObject({
    Authorization: "Bearer sample",
    "Last-Event-ID": "r:6",
  });
});

it("never shows less of an answer, private fields or a wrong order", async () => {
  const server = serve([streaming("long")]);
  const { result } = show(() => useChat("case-1"));
  const answer = () => result.current.data?.messages.at(-1);
  await waitFor(() => expect(answer()?.content).toBe("long"));
  server.change("case-1", {
    version: 1,
    messages: [
      chatMessage("r", "assistant", "lo", "streaming", 2),
      chatMessage("m1", "passenger", "blue bag", "complete", 1),
    ],
  });
  const before = server.fetch.mock.calls.length;
  await waitFor(
    () => expect(server.fetch.mock.calls.length).toBeGreaterThan(before + 1),
    slow,
  );
  expect(answer()?.content).toBe("long");
  server.change("case-1", {
    messages: [
      chatMessage("r", "assistant", "long", "complete", 2),
      chatMessage("m1", "passenger", "blue bag", "complete", 1),
    ],
    ...{ notes: ["internal"] },
  });
  await waitFor(() => expect(answer()?.status).toBe("complete"), slow);
  expect(result.current.data?.messages.map((m) => m.content)).toEqual([
    "blue bag",
    "long",
  ]);
  expect(result.current.data).not.toHaveProperty("notes");
});

it("returns to the login when the session ends during an answer", async () => {
  const server = fakeChatServer([streaming("")]);
  let ended = false;
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    if (path.endsWith("/stream")) ended = true;
    return ended
      ? Response.json({ error: {} }, { status: 401 })
      : server.answer(path, init);
  });
  const { expire } = show(useFollowedChat);
  await waitFor(() => expect(expire).toHaveBeenCalled());
});

it("loads one page of the cases at a time", async () => {
  const chats = Array.from({ length: 13 }, (_, i) =>
    serverChat({ id: `c${i}`, tracking_code: `C-${i}` }),
  );
  const { fetch } = serve(chats);
  const first = await listCases("sample", 1);
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/cases?limit=11&offset=0",
    expect.anything(),
  );
  expect(first.more).toBe(true);
  expect(first.cases).toHaveLength(10);
  const second = await listCases("sample", 2);
  expect(second.more).toBe(false);
  expect(second.cases.map(({ id }) => id)).toEqual(["c10", "c11", "c12"]);
});
