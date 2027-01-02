import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { followReply } from "@/features/cases/api/reply-stream";
import type { Ticket } from "@/features/cases/types/case";
import { passengerKeys } from "@/features/trips/constants/query-keys";
import { withReply } from "@/features/trips/utils/with-reply";

export function useReplyStream(chat?: Ticket | null) {
  const client = useQueryClient();
  const { token } = useSession();
  const answering = chat?.status === "assistant" || chat?.status === "waiting";
  const ticket = chat?.id;
  const reply = answering
    ? chat.messages.find(({ status }) => status === "streaming")?.id
    : undefined;

  useEffect(() => {
    if (!ticket || !reply) return;
    const queryKey = passengerKeys.chat(ticket);
    const started = client
      .getQueryData<Ticket>(queryKey)
      ?.messages.find(({ id }) => id === reply);
    if (!started) return;
    const controller = new AbortController();
    followReply(
      token,
      ticket,
      reply,
      started.content,
      controller.signal,
      (content, status) =>
        client.setQueryData<Ticket>(
          queryKey,
          (shown) => shown && withReply(shown, reply, content, status),
        ),
    ).catch(() => client.invalidateQueries({ queryKey }));
    return () => controller.abort();
  }, [client, token, ticket, reply]);
}
