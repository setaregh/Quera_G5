import {
  Button,
  Card,
  Field,
  Input,
  Select,
  TextArea,
} from "../../../design-system";
import { useId, useState } from "react";
import { owns, time, type StaffCase } from "../../../shared/workflow";
import { useDraft } from "../../cases/useDraft";
import type { OperatorPanelProps } from "../types";

export function CaseDetails({
  c,
  user,
  run,
  data,
}: OperatorPanelProps & { c: StaffCase }) {
  const headingId = useId();
  const ref = { ticket: c.id, version: c.version };
  const [to, assign] = useState("");
  const [reason, set] = useState("");
  const s = c.summary;
  const [edited, edit] = useState<string>();
  const [draftKey, mark] = useState<string>();
  const [note, setNote] = useDraft(user.id + ":" + c.id + ":note");
  return (
    <Card className="grid gap-4" aria-labelledby={headingId}>
      <h2 className="text-section font-bold" id={headingId}>
        جزئیات داخلی
      </h2>
      <p>
        <bdi>{c.vehicle}</bdi> · پایان سفر{" "}
        <time dateTime={c.ended}>{time(c.ended)}</time>
      </p>
      {c.status === "waiting" && (
        <Button onClick={() => run({ ...ref, type: "accept" })}>
          قبول پرونده
        </Button>
      )}
      {owns(c, user.id) && (
        <>
          <Field label="واگذاری به">
            <Select value={to} onChange={(e) => assign(e.target.value)}>
              <option value="">انتخاب همکار</option>
              {data?.staff
                .filter((x) => x.id !== user.id)
                .map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.name}
                  </option>
                ))}
            </Select>
          </Field>
          <Button
            disabled={!to}
            onClick={() => run({ ...ref, type: "handoff", to })}
          >
            واگذاری پرونده
          </Button>
          <details>
            <summary className="min-h-6 cursor-pointer font-bold">
              بستن بدون تحویل
            </summary>
            <Field label="دلیل بستن">
              <Input value={reason} onChange={(e) => set(e.target.value)} />
            </Field>
            <Button
              disabled={!reason.trim()}
              onClick={() => run({ ...ref, type: "close", text: reason })}
            >
              بستن و لغو رزرو فعال
            </Button>
          </details>
        </>
      )}
      <hr className="border-line" />
      <h3 className="font-bold">یادداشت داخلی</h3>
      {c.notes.map((n, i) => (
        <p key={i}>{n}</p>
      ))}
      {c.status !== "closed" && (
        <>
          <Field label="یادداشت داخلی">
            <TextArea
              dir="auto"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </Field>
          <Button
            disabled={!note.trim()}
            onClick={async () => {
              if (await run({ ...ref, type: "note", text: note })) setNote("");
            }}
          >
            ثبت یادداشت داخلی
          </Button>
        </>
      )}
      <hr className="border-line" />
      <h3 className="font-bold">خلاصهٔ گفتگو</h3>
      <Button
        variant="soft"
        disabled={s?.status === "generating"}
        onClick={() => run({ ...ref, type: "summarize" })}
      >
        {s?.status === "generating" ? "در حال تهیه…" : "تهیهٔ خلاصه"}
      </Button>
      <p
        role="status"
        className={s?.status === "failed" ? undefined : "sr-only"}
      >
        {s?.status === "failed"
          ? "تهیهٔ خلاصه ممکن نشد. از متن چت استفاده کنید."
          : s?.status === "generating"
            ? "در حال تهیهٔ خلاصه…"
            : ""}
      </p>
      {s &&
        (edited !== undefined || ["draft", "approved"].includes(s.status)) && (
          <>
            <p role="status" id={`${headingId}-summary-status`}>
              {s.stale
                ? "قدیمی · پیام جدید را بررسی کنید"
                : s.status === "approved"
                  ? "تأیید شده"
                  : "پیش‌نویس"}
            </p>
            <Field label="متن خلاصه">
              <TextArea
                dir="auto"
                aria-describedby={`${headingId}-summary-status`}
                value={edited ?? s.text}
                readOnly={s.status === "approved"}
                onChange={(e) => {
                  mark(s.id);
                  edit(e.target.value);
                }}
              />
            </Field>
            {edited !== undefined && draftKey !== s.id && (
              <Button onClick={() => edit(undefined)}>مشاهدهٔ نسخهٔ جدید</Button>
            )}
            {s.status === "draft" && (
              <div className="flex flex-wrap items-center gap-3">
                <Button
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
                </Button>
                <Button
                  variant="soft"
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
                </Button>
                {edited !== undefined && (
                  <Button onClick={() => edit(undefined)}>بازنشانی</Button>
                )}
              </div>
            )}
          </>
        )}
      <hr className="border-line" />
      <h3 className="font-bold">تاریخچه</h3>
      <ol className="grid gap-4" role="list">
        {c.history.map((h, i) => (
          <li key={i}>
            {h.event} · <bdi>{h.actor}</bdi> ·{" "}
            <time dateTime={h.at}>{time(h.at)}</time>
            <br />
            {h.reason}
          </li>
        ))}
      </ol>
    </Card>
  );
}
