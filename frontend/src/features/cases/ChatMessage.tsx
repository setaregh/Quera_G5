import Markdown, { type Components } from "react-markdown";
import { Check } from "lucide-react";
import { time, type Message } from "../../shared/workflow";
import { senders } from "./senders";

export const messageStates = {
  complete: "ثبت شد",
  streaming: "در حال نوشتن…",
  failed: "خطا",
  interrupted: "پاسخ ناقص",
};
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
}: {
  message: Message;
  mine: boolean;
}) {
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
    <li className={`flex max-w-[92%] gap-2 ${side.item}`}>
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
        <div
          dir="auto"
          className={`my-0.5 w-fit max-w-full rounded-xl px-3 py-1.5 text-sm leading-6 wrap-anywhere whitespace-pre-wrap ${bubble} ${side.bubble} [&_a]:underline [&_h3]:font-bold [&_ol]:list-decimal [&_ol]:ps-6 [&_ul]:list-disc [&_ul]:ps-6 [&_pre]:overflow-auto [&_pre]:[direction:ltr]`}
        >
          <Markdown
            skipHtml
            disallowedElements={["img"]}
            components={messageHeadings}
          >
            {m.content}
          </Markdown>
        </div>
        <small
          className={`flex flex-wrap items-center gap-1 text-xs text-muted ${side.meta}`}
        >
          <time dateTime={m.at}>{time(m.at)}</time>
          {(mine || m.status !== "complete") && (
            <span>· {messageStates[m.status]}</span>
          )}
          {mine && m.status === "complete" && (
            <Check size={12} aria-hidden="true" />
          )}
        </small>
      </div>
    </li>
  );
}
