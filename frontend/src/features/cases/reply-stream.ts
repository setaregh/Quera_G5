import { HttpError } from "../../shared/api";
import type { Message } from "../../shared/workflow";

async function* frames(body: ReadableStream<Uint8Array>) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) return;
      pending = (pending + decoder.decode(value, { stream: true })).replaceAll(
        "\r\n",
        "\n",
      );
      const parts = pending.split("\n\n");
      pending = parts.pop()!;
      for (const frame of parts) {
        const fields = new Map(
          frame.split("\n").map((line) => {
            const i = line.indexOf(":");
            return [line.slice(0, i), line.slice(i + 1).trimStart()] as const;
          }),
        );
        if (fields.has("event")) yield fields;
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
}

export async function followReply(
  token: string,
  ticket: string,
  id: string,
  initial: string,
  signal: AbortSignal,
  publish: (text: string, status: Message["status"]) => void,
) {
  let text = initial;
  // Python counts Unicode code points, while JS string.length counts UTF-16 code units.
  let offset = Array.from(initial).length;
  let attempts = 0;
  while (!signal.aborted) {
    try {
      const response = await fetch(
        `/api/v1/cases/${ticket}/replies/${id}/stream`,
        {
          signal,
          cache: "no-store",
          headers: {
            Authorization: "Bearer " + token,
            Accept: "text/event-stream",
            ...(offset ? { "Last-Event-ID": id + ":" + offset } : {}),
          },
        },
      );
      if (!response.ok) throw new HttpError(response.status, "");
      if (!response.body) throw new Error("Missing stream");
      for await (const fields of frames(response.body)) {
        if (signal.aborted) return;
        const event = fields.get("event");
        if (event === "error") break;
        const data = JSON.parse(fields.get("data") ?? "{}");
        if (
          event === "done" &&
          ["complete", "failed", "interrupted"].includes(data.status)
        ) {
          publish(text, data.status);
          return;
        }
        if (event === "delta" && typeof data.content === "string") {
          const end = offset + Array.from(data.content).length;
          if (fields.get("id") !== id + ":" + end) break;
          offset = end;
          text += data.content;
          publish(text, "streaming");
          attempts = 0;
        }
      }
    } catch (e) {
      if (signal.aborted) return;
      if (e instanceof HttpError && e.status < 500) throw e;
    }
    // Regular case polling remains active when streaming is unavailable.
    if (++attempts > 3) return;
    await new Promise((resolve) => setTimeout(resolve, attempts * 400));
  }
}
