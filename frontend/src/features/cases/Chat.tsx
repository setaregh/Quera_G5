import { Button, Card, InlineAlert } from "../../design-system";
import { useEffect, useId, useRef } from "react";
import Markdown, { type Components } from "react-markdown";
import type { User } from "../../shared/api";
import {
  owns,
  time,
  types,
  type Run,
  type Ticket,
} from "../../shared/workflow";
import { Composer } from "./Composer";
import { CaseStatusBadge } from "./CaseStatusBadge";

const senders = {
  passenger: "مسافر",
  assistant: "دستیار",
  operator: "کارشناس",
  system: "سامانه",
};
const labels = {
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

export function Chat({
  ticket: c,
  user,
  run,
  pageHeading = false,
}: {
  ticket: Ticket;
  user: User;
  run: Run;
  pageHeading?: boolean;
}) {
  const headingId = useId();
  const Heading = pageHeading ? "h1" : "h2";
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
    <Card className="grid gap-4" aria-labelledby={headingId}>
      <div className="flex flex-wrap items-center gap-3 justify-between">
        <Heading
          className={`font-bold ${pageHeading ? "text-page" : "text-section"}`}
          id={headingId}
          tabIndex={-1}
          data-case-heading
        >
          {types[c.kind]} · <bdi>{c.code}</bdi>
        </Heading>
        <div className="flex flex-wrap items-center gap-3">
          <CaseStatusBadge status={c.status} />
          {c.owner && (
            <small className="text-muted">
              <bdi>{c.owner.name}</bdi>
            </small>
          )}
        </div>
      </div>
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
        className="max-h-[53vh] overflow-auto"
      >
        <ol className="flex flex-col gap-3" role="list">
          {c.messages.map((m) => (
            <li
              key={m.id}
              className={`max-w-[88%] rounded-[14px] px-4 py-3 whitespace-pre-wrap ${m.sender === user.role ? "self-start bg-message-own" : "self-end bg-neutral-bg"}`}
            >
              <small className="text-muted">
                {senders[m.sender]} · <time dateTime={m.at}>{time(m.at)}</time>{" "}
                · {labels[m.status]}
              </small>
              <div
                dir="auto"
                className="[&_a]:underline [&_h3]:font-bold [&_ol]:list-decimal [&_ol]:ps-6 [&_ul]:list-disc [&_ul]:ps-6 [&_pre]:overflow-auto [&_pre]:[direction:ltr]"
              >
                <Markdown
                  skipHtml
                  disallowedElements={["img"]}
                  components={messageHeadings}
                >
                  {m.content}
                </Markdown>
              </div>
            </li>
          ))}
        </ol>
      </div>
      <p className="sr-only" role="status">
        {last?.sender === "assistant"
          ? `${senders.assistant} · ${labels[last.status]}`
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
          {!c.owner &&
            c.status !== "closed" &&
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
          فقط مسئول پرونده می‌تواند پاسخ بدهد. پیش‌نویس شما محفوظ است.
        </InlineAlert>
      )}
      {c.status !== "closed" && (
        <Composer
          key={c.id}
          scope={user.id + ":" + c.id + ":send"}
          disabled={staff ? !active : last?.status === "streaming"}
          label={staff ? "ارسال پاسخ به مسافر" : "ارسال پیام"}
          submit={(text) => run({ ...ref, type: "send", text })}
        />
      )}
    </Card>
  );
}
