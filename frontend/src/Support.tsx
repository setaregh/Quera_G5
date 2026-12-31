import { useState, useEffect, useRef } from "react";
import Markdown from "react-markdown";
import type { User } from "./api";
import {
  type Snapshot,
  type StaffCase,
  type Ticket,
  owns,
  states,
  types,
  time,
} from "./workflow";
import { Composer, Options, useDraft, type Run } from "./shared";
export type Panel = {
  data?: Extract<Snapshot, { role: "operator" }>;
  user: User;
  run: Run;
  open: (id: string) => void;
};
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
export function Chat({
  ticket: c,
  user,
  run,
}: {
  ticket: Ticket;
  user: User;
  run: Run;
}) {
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
    <article className="grid gap-4">
      <div className="row justify-between">
        <h2>
          {types[c.kind]} · <bdi>{c.code}</bdi>
        </h2>
        <span className="pill">
          {states[c.status]} {c.owner?.name}
        </span>
      </div>
      <div
        ref={log}
        onScroll={(e) => {
          const n = e.currentTarget;
          follow.current = n.scrollHeight - n.clientHeight - n.scrollTop < 60;
        }}
        role="log"
        className="chat"
      >
        {c.messages.map((m) => (
          <div
            key={m.id}
            className={m.sender === user.role ? "mine" : "bubble"}
          >
            <small>
              {senders[m.sender]} · {time(m.at)} · {labels[m.status]}
            </small>
            <Markdown skipHtml disallowedElements={["img"]}>
              {m.content}
            </Markdown>
          </div>
        ))}
      </div>
      {!staff && (
        <div className="row">
          {c.status === "assistant" && (
            <button
              className="light"
              onClick={() => run({ ...ref, type: "escalate" })}
            >
              درخواست کارشناس
            </button>
          )}
          {!c.owner &&
            c.status !== "closed" &&
            last?.sender === "assistant" &&
            (last.status === "streaming" ? (
              <button
                onClick={() => run({ ...ref, type: "stop", message: last.id })}
              >
                توقف پاسخ
              </button>
            ) : (
              last.status !== "complete" && (
                <button
                  onClick={() =>
                    run({ ...ref, type: "retry", message: last.id })
                  }
                >
                  تلاش دوباره
                </button>
              )
            ))}
        </div>
      )}
      {staff && !active && c.status !== "closed" && (
        <p className="notice">
          فقط مسئول پرونده می‌تواند پاسخ بدهد. پیش‌نویس شما محفوظ است.
        </p>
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
    </article>
  );
}
function Details({ c, user, run, data }: Panel & { c: StaffCase }) {
  const ref = { ticket: c.id, version: c.version };
  const [to, assign] = useState("");
  const [reason, set] = useState("");
  const s = c.summary;
  const [edited, edit] = useState<string>();
  const [draftKey, mark] = useState<string>();
  const [note, setNote] = useDraft(user.id + ":" + c.id + ":note");
  return (
    <article className="grid gap-4">
      <h2>جزئیات داخلی</h2>
      <p>
        {c.vehicle} · پایان سفر {time(c.ended)}
      </p>
      {c.status === "waiting" && (
        <button onClick={() => run({ ...ref, type: "accept" })}>
          قبول پرونده
        </button>
      )}
      {owns(c, user.id) && (
        <>
          <label>
            واگذاری به
            <select value={to} onChange={(e) => assign(e.target.value)}>
              <option value="">انتخاب همکار</option>
              {data?.staff
                .filter((x) => x.id !== user.id)
                .map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.name}
                  </option>
                ))}
            </select>
          </label>
          <button
            disabled={!to}
            onClick={() => run({ ...ref, type: "handoff", to })}
          >
            واگذاری پرونده
          </button>
          <details>
            <summary>بستن بدون تحویل</summary>
            <label>
              دلیل بستن
              <input value={reason} onChange={(e) => set(e.target.value)} />
            </label>
            <button
              disabled={!reason.trim()}
              onClick={() => run({ ...ref, type: "close", text: reason })}
            >
              بستن و لغو رزرو فعال
            </button>
          </details>
        </>
      )}
      <hr />
      <h2>یادداشت داخلی</h2>
      {c.notes.map((n, i) => (
        <p key={i}>{n}</p>
      ))}
      {c.status !== "closed" && (
        <>
          <textarea
            aria-label="یادداشت داخلی"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <button
            disabled={!note.trim()}
            onClick={async () => {
              if (await run({ ...ref, type: "note", text: note })) setNote("");
            }}
          >
            ثبت یادداشت داخلی
          </button>
        </>
      )}
      <hr />
      <h2>خلاصهٔ گفتگو</h2>
      <button
        className="light"
        disabled={s?.status === "generating"}
        onClick={() => run({ ...ref, type: "summarize" })}
      >
        {s?.status === "generating" ? "در حال تهیه…" : "تهیهٔ خلاصه"}
      </button>
      {s?.status === "failed" && (
        <p>تهیهٔ خلاصه ممکن نشد. از متن چت استفاده کنید.</p>
      )}
      {s &&
        (edited !== undefined || ["draft", "approved"].includes(s.status)) && (
          <>
            <p>
              {s.stale
                ? "قدیمی · پیام جدید را بررسی کنید"
                : s.status === "approved"
                  ? "تأیید شده"
                  : "پیش‌نویس"}
            </p>
            <textarea
              aria-label="متن خلاصه"
              value={edited ?? s.text}
              readOnly={s.status === "approved"}
              onChange={(e) => {
                mark(s.id);
                edit(e.target.value);
              }}
            />
            {edited !== undefined && draftKey !== s.id && (
              <button onClick={() => edit(undefined)}>مشاهدهٔ نسخهٔ جدید</button>
            )}
            {s.status === "draft" && (
              <div className="row">
                <button
                  disabled={
                    s.stale ||
                    !(edited ?? s.text).trim() ||
                    (edited !== undefined && !!draftKey && draftKey !== s.id)
                  }
                  onClick={async () => {
                    if (
                      await run({
                        ...ref,
                        type: "approve",
                        summary: s.id,
                        text: edited ?? s.text,
                      })
                    )
                      edit(undefined);
                  }}
                >
                  تأیید
                </button>
                <button
                  className="light"
                  onClick={async () => {
                    if (
                      await run({
                        ...ref,
                        type: "reject",
                        summary: s.id,
                        text: "",
                      })
                    )
                      edit(undefined);
                  }}
                >
                  رد
                </button>
                {edited !== undefined && (
                  <button onClick={() => edit(undefined)}>بازنشانی</button>
                )}
              </div>
            )}
          </>
        )}
      <hr />
      <h2>تاریخچه</h2>
      {c.history.map((h, i) => (
        <p key={i}>
          {h.event} · {h.actor} · {time(h.at)}
          <br />
          {h.reason}
        </p>
      ))}
    </article>
  );
}
export function Support(props: Panel & { selected: string }) {
  const { data, user, run, open, selected } = props;
  const [tab, change] = useState("waiting");
  const [q, search] = useState("");
  const [kind, filter] = useState("");
  const rows = data?.cases.filter(
    (c) =>
      (q.trim()
        ? c.code.toLowerCase().includes(q.trim().toLowerCase())
        : tab === "mine"
          ? owns(c, user.id)
          : c.status === tab) &&
      (!kind || c.kind === kind),
  );
  const ticket = data?.cases.find((c) => c.id === selected);
  return (
    <section className="grid gap-5">
      <h1>پنل پشتیبانی</h1>
      <nav>
        {Object.entries({
          waiting: "منتظر کارشناس",
          mine: "پرونده‌های من",
          closed: "بسته‌شده",
        }).map(([key, title]) => (
          <button
            key={key}
            aria-pressed={tab === key && !q}
            onClick={() => {
              change(key);
              search("");
            }}
          >
            {title}
          </button>
        ))}
      </nav>
      <div className="fields">
        <input
          aria-label="جست‌وجوی پرونده"
          placeholder="کد پیگیری در همهٔ پرونده‌ها"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        <select aria-label="نوع وسیله" onChange={(e) => filter(e.target.value)}>
          <option value="">همهٔ وسایل</option>
          <Options />
        </select>
      </div>
      {rows?.length === 0 && <p>پرونده‌ای پیدا نشد.</p>}
      <div className="row">
        {rows?.map((c) => (
          <button
            key={c.id}
            className="light"
            aria-pressed={selected === c.id}
            onClick={() => open(c.id)}
          >
            {c.code} · {types[c.kind]} · {c.owner?.name ?? states[c.status]}
          </button>
        ))}
      </div>
      {ticket && (
        <div className="grid gap-4 items-start lg:grid-cols-[2fr_1fr]">
          <Chat ticket={ticket} user={user} run={run} />
          <Details key={ticket.id} c={ticket} {...props} />
        </div>
      )}
    </section>
  );
}
