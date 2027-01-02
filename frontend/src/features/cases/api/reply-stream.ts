import { openStream } from "@/lib/http/client";
import { HttpError } from "@/lib/http/http-error";
import type { Message } from "@/features/cases/types/case";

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
  let offset = Array.from(initial).length;
  let attempts = 0;
  while (!signal.aborted) {
    try {
      const stream = await openStream(
        `cases/${ticket}/replies/${id}/stream`,
        token,
        signal,
        offset ? `${id}:${offset}` : undefined,
      );
      for await (const fields of frames(stream)) {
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
    if (++attempts > 3) return;
    await new Promise((resolve) => setTimeout(resolve, attempts * 400));
  }
}
