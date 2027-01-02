import { it, vi, afterEach, expect } from "vitest";
import { followReply } from "@/features/cases/api/reply-stream";
afterEach(() => vi.unstubAllGlobals());
it("reconnects at the saved code point offset after split UTF-8 frames", async () => {
  const chunk = new TextEncoder().encode(
    'id: r:2\r\nevent: delta\r\ndata: {"content":"ب"}\r\n\r\n',
  );
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      new Response(
        new ReadableStream({
          start(c) {
            for (const b of chunk) c.enqueue(Uint8Array.of(b));
            c.close();
          },
        }),
      ),
    )
    .mockResolvedValueOnce(
      new Response('event: done\ndata: {"status":"complete"}\n\n'),
    );
  vi.stubGlobal("fetch", fetch);
  const publish = vi.fn();
  await followReply(
    "token",
    "case",
    "r",
    "🙂",
    new AbortController().signal,
    publish,
  );
  expect(fetch.mock.calls[0][1].headers["Last-Event-ID"]).toBe("r:1");
  expect(fetch.mock.calls[1][1].headers["Last-Event-ID"]).toBe("r:2");
  expect(publish.mock.calls).toEqual([
    ["🙂ب", "streaming"],
    ["🙂ب", "complete"],
  ]);
});
