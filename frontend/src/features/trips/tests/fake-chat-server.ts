import type { PassengerChat } from "@/features/trips/types/server-case";

export const at = "2026-12-20T15:54:00Z";
type ChatMessage = PassengerChat["messages"][number];

export const chatMessage = (
  id: string,
  sender_type: ChatMessage["sender_type"],
  content: string,
  status: ChatMessage["status"] = "complete",
  seq = 0,
): ChatMessage => ({
  id,
  seq,
  sender_type,
  content,
  status,
  created_at: at,
});

export const serverChat = (
  changes: Partial<PassengerChat> = {},
): PassengerChat => ({
  id: "case-1",
  version: 1,
  tracking_code: "C-101",
  trip_id: "t",
  item_type: "bag",
  status: "assistant",
  assigned_operator: null,
  created_at: at,
  messages: [chatMessage("m1", "passenger", "blue bag")],
  ...changes,
});

export const events = (...list: [string, object, string?][]) =>
  new Response(
    list
      .map(
        ([name, data, id]) =>
          `${id ? `id: ${id}\n` : ""}event: ${name}\ndata: ${JSON.stringify(data)}\n\n`,
      )
      .join(""),
  );

export function fakeChatServer(chats: PassengerChat[] = []) {
  const sent: { path: string; body?: Record<string, string> }[] = [];
  const change = (id: string, changes: Partial<PassengerChat>) => {
    chats = chats.map((c) =>
      c.id === id ? { ...c, version: c.version + 1, ...changes } : c,
    );
  };
  function answer(path: string, init?: RequestInit): Response | undefined {
    const [, id, action] =
      /^\/api\/v1\/cases(?:\/([^/?]+))?(?:\/(.+))?/.exec(path) ?? [];
    if (!path.startsWith("/api/v1/cases")) return;
    const chat = chats.find((c) => c.id === id);
    if (init?.method !== "POST") {
      if (!id) {
        const asked = new URLSearchParams(path.split("?")[1]);
        const trip = asked.get("trip_id");
        const offset = Number(asked.get("offset"));
        const limit = Number(asked.get("limit"));
        return Response.json(
          chats
            .filter((c) => !trip || c.trip_id === trip)
            .slice(offset, offset + limit)
            .map(({ messages: _, ...c }) => c),
        );
      }
      return chat
        ? Response.json(chat)
        : Response.json({ error: {} }, { status: 404 });
    }
    const body = init.body ? JSON.parse(String(init.body)) : undefined;
    sent.push({ path: path.replace("/api/v1/", ""), body });
    if (!id) {
      const created = serverChat({
        id: `case-${chats.length + 1}`,
        item_type: body.item_type,
        trip_id: body.trip_id,
        messages: [chatMessage("m1", "passenger", body.summary)],
      });
      chats = [created, ...chats];
      return Response.json(created, { status: 201 });
    }
    if (!chat) return Response.json({ error: {} }, { status: 404 });
    if (action === "messages")
      change(id, {
        messages: [
          ...chat.messages,
          chatMessage(body.client_message_id, "passenger", body.content),
        ],
      });
    if (action === "reply")
      change(id, {
        messages: [
          ...chat.messages,
          chatMessage(`r${chat.messages.length}`, "assistant", "Which color?"),
        ],
      });
    if (action === "operator-request") change(id, { status: "waiting" });
    return Response.json({});
  }
  const countOf = (trip: string) =>
    chats.filter((c) => c.trip_id === trip).length;
  return { sent, change, answer, countOf };
}
