import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Alert } from "@/components/ui/alert";
import { Spinner } from "@/components/ui/spinner";
import type { User } from "@/features/auth/types/session";
import { owns } from "@/features/cases/utils/owns";
import type { Message, Ticket } from "@/features/cases/types/case";
import type { RunChatAction } from "@/features/cases/types/chat-action";
import { Composer } from "./Composer";
import { CopyCode } from "@/components/CopyCode";
import { ChatHeader } from "./ChatHeader";
import { ChatMessage } from "./ChatMessage";
import { messageStates } from "@/features/cases/constants/message-states";
import { senders } from "@/features/cases/constants/senders";
import { SupporterIcon } from "./SupporterIcon";
import { TypingDots } from "./TypingDots";
import { useEffect, useId, useRef, type ReactNode } from "react";

const withoutRetried = (messages: Message[]) =>
  messages.filter(
    (m, i) =>
      !(
        m.sender === "assistant" &&
        (m.status === "interrupted" || m.status === "failed") &&
        messages[i + 1]?.sender === "assistant"
      ),
  );

export function Chat({
  ticket: c,
  user,
  run,
  docked = false,
  back,
  actions,
}: {
  ticket: Ticket;
  user: User;
  run: RunChatAction;
  docked?: boolean;
  back?: () => void;
  actions?: ReactNode;
}) {
  const headingId = useId();
  const staff = user.role === "operator";
  const active = owns(c, user.id);
  const ref = { ticket: c.id };
  const last = c.messages.at(-1);
  const assisted = !staff && !c.owner && c.status !== "closed";
  const canStop =
    assisted && last?.sender === "assistant" && last.status === "streaming";
  const canRetry =
    assisted &&
    c.status === "assistant" &&
    (last?.sender === "passenger" ||
      last?.status === "interrupted" ||
      last?.status === "failed");
  const log = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  useEffect(() => {
    follow.current = true;
  }, [c.id]);
  useEffect(() => {
    const node = log.current;
    if (node && follow.current) node.scrollTop = node.scrollHeight;
  }, [c.id, c.status, last?.id, last?.content]);
  return (
    <Card
      className={`@container flex flex-col gap-4 ${docked ? "p-5! @2xl:sticky @2xl:top-4 @2xl:max-h-[calc(100dvh-2rem)] panes:h-full" : ""}`}
      aria-labelledby={headingId}
    >
      <ChatHeader
        ticket={c}
        headingId={headingId}
        back={back}
        backLabel={staff ? "بازگشت به صف" : "بازگشت به فهرست"}
        codeAction={!staff && <CopyCode code={c.code} />}
        actions={
          staff
            ? actions
            : c.status === "assistant" && (
                <Button
                  size="sm"
                  onClick={() => run({ ...ref, type: "escalate" })}
                >
                  <SupporterIcon size={16} aria-hidden="true" />
                  درخواست کارشناس
                </Button>
              )
        }
      />
      <div
        ref={log}
        onScroll={(e) => {
          const n = e.currentTarget;
          follow.current = n.scrollHeight - n.clientHeight - n.scrollTop < 60;
        }}
        role="log"
        aria-label="پیام‌های گفتگو"
        aria-relevant="additions"
        tabIndex={0}
        className={`max-h-[53vh] -me-4 overflow-auto scrollbar-soft ${docked ? "panes:max-h-none panes:min-h-0 panes:flex-1" : ""}`}
      >
        {!c.messages.length && (
          <p
            role="status"
            className={`text-sm text-muted ${c.loading ? "flex justify-center py-6" : ""}`}
          >
            {c.loading ? (
              <Spinner size={20} label="در حال دریافت پیام‌ها" />
            ) : (
              "هنوز پیامی ثبت نشده است."
            )}
          </p>
        )}
        <ol className="flex w-[100cqw] flex-col gap-3" role="list">
          {withoutRetried(c.messages).map((m) => (
            <ChatMessage
              key={m.id}
              message={m}
              mine={m.sender === user.role}
              replaced={m !== last}
              retry={
                canRetry && m === last
                  ? () => run({ ...ref, type: "retry", message: m.id })
                  : undefined
              }
            />
          ))}
        </ol>
        {!staff && c.status === "waiting" && (
          <p
            role="status"
            className="mt-5 flex w-[100cqw] items-center justify-center gap-2 text-xs text-muted"
          >
            <SupporterIcon className="flex-none" size={16} aria-hidden="true" />
            در انتظار پیوستن کارشناس
            <TypingDots />
          </p>
        )}
      </div>
      <p className="sr-only" role="status">
        {last?.sender === "assistant"
          ? `${senders.assistant.name} · ${messageStates[last.status]}`
          : ""}
      </p>
      {staff && !active && c.status !== "closed" && (
        <Alert variant="warning">
          فقط کارشناس این پرونده می‌تواند پاسخ بدهد. پیش‌نویس شما محفوظ است.
        </Alert>
      )}
      {c.status !== "closed" && (
        <Composer
          key={c.id}
          scope={user.id + ":" + c.id + ":send"}
          disabled={staff ? !active : last?.status === "streaming"}
          label={staff ? "ارسال پاسخ به مسافر" : "ارسال پیام"}
          placeholder={staff ? "پاسخ به مسافر…" : " "}
          action="ارسال"
          submit={(text) => run({ ...ref, type: "send", text })}
          stop={
            last && canStop
              ? () => run({ ...ref, type: "stop", message: last.id })
              : undefined
          }
        />
      )}
    </Card>
  );
}
