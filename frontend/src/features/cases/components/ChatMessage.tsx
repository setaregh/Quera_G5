import Markdown, { type Components } from "react-markdown";
import { Check, CircleAlert, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatTime } from "@/lib/format-time";
import type { Message } from "@/features/cases/types/case";
import { messageStates } from "@/features/cases/constants/message-states";
import { senders } from "@/features/cases/constants/senders";
import { TypingDots } from "./TypingDots";

const messageHeadings: Components = {
  h1: "h3",
  h2: "h3",
  h3: "h3",
  h4: "h3",
  h5: "h3",
  h6: "h3",
};

export function ChatMessage({
  message: m,
  mine,
  replaced = false,
  retry,
}: {
  message: Message;
  mine: boolean;
  replaced?: boolean;
  retry?: () => void;
}) {
  const unfinished = m.status === "interrupted" || m.status === "failed";
  const problem = unfinished
    ? m.content
      ? "پاسخ ناقص ماند"
      : "پاسخی نرسید"
    : retry && "هنوز پاسخی نرسیده است";
  const { name, Icon, bubble, icon } = senders[m.sender];
  const side = mine
    ? {
        item: "self-start",
        text: "text-start",
        bubble: "",
        meta: "justify-start",
      }
    : m.sender === "system"
      ? {
          item: "self-center",
          text: "text-center",
          bubble: "mx-auto",
          meta: "justify-center",
        }
      : {
          item: "self-end flex-row-reverse",
          text: "text-end",
          bubble: "ms-auto",
          meta: "justify-end",
        };
  return (
    <li
      className={`flex max-w-[92%] gap-2 ${side.item} ${unfinished && replaced ? "opacity-60" : ""}`}
    >
      {Icon && (
        <span
          className={`grid size-8 flex-none place-items-center rounded-full ${bubble} ${icon}`}
        >
          <Icon size={16} aria-hidden="true" />
        </span>
      )}
      <div className="min-w-0">
        <strong className={`block text-xs font-medium ${side.text}`}>
          {name}
        </strong>
        {(m.content || m.status === "streaming") && (
          <div
            dir="auto"
            className={`my-0.5 w-fit max-w-full rounded-xl px-3 py-1.5 text-sm leading-6 wrap-anywhere whitespace-pre-wrap ${unfinished ? "border border-dashed border-assistant-text/40 bg-surface" : bubble} ${side.bubble} [&_a]:underline [&_h3]:font-bold [&_ol]:list-decimal [&_ol]:ps-6 [&_ul]:list-disc [&_ul]:ps-6 [&_pre]:overflow-auto [&_pre]:[direction:ltr]`}
          >
            {m.status === "streaming" && !m.content && <TypingDots />}
            <Markdown
              skipHtml
              disallowedElements={["img"]}
              components={messageHeadings}
            >
              {m.content}
            </Markdown>
          </div>
        )}
        <small
          className={`flex flex-wrap items-center gap-1 text-xs text-muted ${side.meta}`}
        >
          <time dateTime={m.at}>{formatTime(m.at)}</time>
          {(mine || m.status === "streaming") && (
            <span>· {messageStates[m.status]}</span>
          )}
          {mine && m.status === "complete" && (
            <Check size={12} aria-hidden="true" />
          )}
        </small>
        {problem && (
          <div
            className={`mt-1 flex flex-wrap items-center gap-2 text-xs ${side.meta}`}
          >
            <span className="flex items-center gap-1 text-warning-text">
              <CircleAlert size={14} aria-hidden="true" />
              {problem}
            </span>
            {retry && (
              <Button variant="soft" size="sm" onClick={retry}>
                <RotateCcw size={14} aria-hidden="true" />
                تلاش دوباره
              </Button>
            )}
          </div>
        )}
      </div>
    </li>
  );
}
