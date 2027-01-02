import type { Message, Ticket } from "@/features/cases/types/case";

export function withReply(
  chat: Ticket,
  id: string,
  content: string,
  status: Message["status"],
): Ticket {
  const reply = chat.messages.find((message) => message.id === id);
  if (reply?.status !== "streaming" || content.length < reply.content.length)
    return chat;
  return {
    ...chat,
    messages: chat.messages.map((message) =>
      message === reply ? { ...message, content, status } : message,
    ),
  };
}
