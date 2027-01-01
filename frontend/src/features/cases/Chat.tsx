import { Button, Card, InlineAlert } from "../../design-system";
import { useEffect, useId, useRef, type ReactNode } from "react";
import type { User } from "../../shared/api";
import { owns, type Run, type Ticket } from "../../shared/workflow";
import { Composer } from "./Composer";
import { ChatHeader } from "./ChatHeader";
import { ChatMessage, messageStates } from "./ChatMessage";
import { senders } from "./senders";

export function Chat({
  ticket: c,
  user,
  run,
  pageHeading = false,
  docked = false,
  back,
  actions,
}: {
  ticket: Ticket;
  user: User;
  run: Run;
  pageHeading?: boolean;
  docked?: boolean;
  back?: () => void;
  actions?: ReactNode;
}) {
  const headingId = useId();
  const staff = user.role === "operator";
  const active = owns(c, user.id);
  const ref = { ticket: c.id, version: c.version };
  const last = c.messages.at(-1);
  const log = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  useEffect(() => {
    follow.current = true;
  }, [c.id]);
  useEffect(() => {
    const node = log.current;
    if (node && follow.current) node.scrollTop = node.scrollHeight;
  }, [c.id, last?.id, last?.content]);
  return (
    <Card
      className={`@container flex flex-col gap-4 ${docked ? "p-5! @2xl:sticky @2xl:top-4 @2xl:max-h-[calc(100dvh-2rem)] panes:h-full" : ""}`}
      aria-labelledby={headingId}
    >
      <ChatHeader
        ticket={c}
        headingId={headingId}
        pageHeading={pageHeading}
        back={back}
        actions={actions}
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
          <p className="text-sm text-muted">هنوز پیامی ثبت نشده است.</p>
        )}
        <ol className="flex w-[100cqw] flex-col gap-3" role="list">
          {c.messages.map((m) => (
            <ChatMessage key={m.id} message={m} mine={m.sender === user.role} />
          ))}
        </ol>
      </div>
      <p className="sr-only" role="status">
        {last?.sender === "assistant"
          ? `${senders.assistant.name} · ${messageStates[last.status]}`
          : ""}
      </p>
      {!staff && (
        <div className="flex flex-wrap items-center gap-3">
          {c.status === "assistant" && (
            <Button
              variant="soft"
              onClick={() => run({ ...ref, type: "escalate" })}
            >
              درخواست کارشناس
            </Button>
          )}
          {(c.status === "assistant" || c.status === "waiting") &&
            last?.sender === "assistant" &&
            (last.status === "streaming" ? (
              <Button
                onClick={() => run({ ...ref, type: "stop", message: last.id })}
              >
                توقف پاسخ
              </Button>
            ) : (
              last.status !== "complete" && (
                <Button
                  onClick={() =>
                    run({ ...ref, type: "retry", message: last.id })
                  }
                >
                  تلاش دوباره
                </Button>
              )
            ))}
        </div>
      )}
      {staff && !active && c.status !== "closed" && (
        <InlineAlert tone="warning">
          فقط کارشناس این پرونده می‌تواند پاسخ بدهد. پیش‌نویس شما محفوظ است.
        </InlineAlert>
      )}
      {!staff &&
        (c.status === "assistant" || c.status === "waiting") &&
        last?.sender === "passenger" && (
          <Button
            onClick={() => run({ ...ref, type: "retry", message: last.id })}
          >
            دریافت پاسخ دستیار
          </Button>
        )}
      {c.status !== "closed" && (
        <Composer
          key={c.id}
          scope={user.id + ":" + c.id + ":send"}
          disabled={staff ? !active : last?.status === "streaming"}
          label={staff ? "ارسال پاسخ به مسافر" : "ارسال پیام"}
          placeholder={staff ? "پاسخ به مسافر…" : "پیام شما…"}
          action="ارسال"
          submit={(text) => run({ ...ref, type: "send", text })}
        />
      )}
    </Card>
  );
}
