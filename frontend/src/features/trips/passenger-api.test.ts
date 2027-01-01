import { afterEach, expect, it, vi } from "vitest";
import { passengerWorkflow as api } from "./passenger-api";
import { firstView } from "../../shared/workflow";
const session = {
  token: "demo",
  expires: Infinity,
  user: {
    id: "p",
    username: "test",
    full_name: "Passenger",
    role: "passenger" as const,
  },
};
afterEach(() => vi.unstubAllGlobals());
it("ignores late ownership and shorter streaming snapshots, and projects passenger fields only", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  async function read(version: number, content: string) {
    fetch.mockResolvedValueOnce(
      Response.json({
        id: "c",
        trip_id: "t",
        tracking_code: "C-1",
        item_type: "bag",
        version,
        assigned_operator:
          version === 2 ? { id: "staff", full_name: "Sara" } : null,
        status: version === 2 ? "in_progress" : "assistant",
        notes: ["internal"],
        messages: [
          {
            seq: 2,
            id: "b",
            content,
            sender_type: "assistant",
            status: version === 2 ? "interrupted" : "streaming",
          },
          {
            seq: 1,
            id: "a",
            sender_type: "passenger",
            status: "complete",
            content: "hello",
          },
        ],
      }),
    );
    return (await api.read(session, firstView, "c")).cases[0];
  }
  await read(1, "long");
  expect((await read(1, "lo")).messages.map((m) => m.content)).toEqual([
    "hello",
    "long",
  ]);
  await read(2, "long");
  const ticket = await read(1, "late");
  expect(ticket.owner).toEqual({ name: "Sara" });
  expect(ticket.messages[1].status).toBe("interrupted");
  expect(ticket).not.toHaveProperty("notes");
});
it("keeps an acknowledged case when the first reply fails, then retries only the reply", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(Response.json({ id: "c" }))
    .mockRejectedValueOnce(new TypeError())
    .mockResolvedValueOnce(Response.json({}));
  vi.stubGlobal("fetch", fetch);
  const result = await api.execute(
    session,
    { type: "open", trip: "t", kind: "bag", text: "bag" },
    "id",
  );
  expect(result.ticket).toBe("c");
  expect(result.replyError).toBeTruthy();
  await api.execute(
    session,
    { type: "retry", ticket: "c", version: 1, message: "a" },
    "other",
  );
  expect(fetch.mock.calls.map(([path]) => path)).toEqual([
    "/api/v1/cases",
    "/api/v1/cases/c/reply",
    "/api/v1/cases/c/reply",
  ]);
});
