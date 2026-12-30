import { useState } from "react";
import {
  availability,
  types,
  time,
  owns,
  type Report,
  type Item,
} from "./workflow";
import type { Panel } from "./Support";
import { Options } from "./shared";
function Editor({
  report,
  item,
  run,
  data,
  done,
}: Panel & { report?: Report; item?: Item; done: () => void }) {
  const [version] = useState(item?.version);
  const fields = {
    vehicle: "ماشین و پلاک",
    place: "محل پیدا شدن",
    found: "زمان پیدا شدن به وقت تهران",
    description: "توضیحات راننده",
    mark: "نشانهٔ خصوصی",
  };
  return (
    <form
      className="grid gap-4"
      onSubmit={async (e) => {
        e.preventDefault();
        const values = Object.fromEntries(
          new FormData(e.currentTarget),
        ) as unknown as Report;
        values.found = new Date(values.found + "+03:30").toISOString();
        if (
          await run({
            type: "report",
            report: { ...values, code: report?.code ?? "" },
            item: item?.id,
            version,
          })
        )
          done();
      }}
    >
      <h2>{report ? "ویرایش " + report.code : "ثبت گزارش راننده"}</h2>
      <div className="fields">
        <label>
          نوع وسیله
          <select name="kind" defaultValue={report?.kind}>
            <Options />
          </select>
        </label>
        {Object.entries(fields).map(([key, title]) => (
          <label key={key}>
            {title}
            <input
              name={key}
              required
              pattern={key === "found" ? undefined : ".*\\S.*"}
              type={key === "found" ? "datetime-local" : "text"}
              defaultValue={
                key === "found" && report
                  ? new Date(Date.parse(report.found) + 12600000)
                      .toISOString()
                      .slice(0, 16)
                  : report?.[key as keyof Report]
              }
            />
          </label>
        ))}
      </div>
      <button disabled={!data}>ذخیرهٔ گزارش</button>
    </form>
  );
}
function RecordCard(props: Panel & { item: Item }) {
  const { item: i, data, run, user, open } = props;
  const [editing, edit] = useState("");
  const [reason, set] = useState("");
  const [other, merge] = useState("");
  const r = i.reservation;
  const current = data?.cases.find((c) => c.id === r?.ticket);
  const matches = i.matches.flatMap((m) => {
    const c = data?.cases.find((c) => c.id === m.ticket);
    return c ? [{ c, why: m.why }] : [];
  });
  return (
    <article className="grid gap-4">
      <div className="row justify-between">
        <h2>{i.reports.map((x) => x.code).join(" / ")}</h2>
        <span className="pill">{availability[i.status]}</span>
      </div>
      {i.reports.map((x) => (
        <div className="grid gap-2" key={x.code}>
          <strong>
            {x.code} · {types[x.kind]} · {x.vehicle}
          </strong>
          <p>
            {x.place} · {time(x.found)} · {x.description}
          </p>
          <p className="notice">نشانهٔ خصوصی · {x.mark}</p>
          <div>
            <button
              className="light"
              onClick={() => edit(editing === x.code ? "" : x.code)}
            >
              {editing === x.code ? "انصراف" : "ویرایش"}
            </button>
          </div>
          {editing === x.code && (
            <Editor {...props} report={x} done={() => edit("")} />
          )}
        </div>
      ))}
      <details>
        <summary>ادغام گزارش تکراری</summary>
        <select
          aria-label="گزارش تکراری"
          value={other}
          onChange={(e) => merge(e.target.value)}
        >
          <option value="">انتخاب گزارش</option>
          {data?.items
            .filter((x) => x.id !== i.id)
            .map((x) => (
              <option key={x.id} value={x.id}>
                {x.reports.map((r) => r.code).join(" / ")}
              </option>
            ))}
        </select>
        {r && data?.items.find((x) => x.id === other)?.reservation ? (
          <p role="alert">ابتدا یکی از دو رزرو فعال باید لغو شود.</p>
        ) : (
          <button
            disabled={!other}
            onClick={() =>
              run({ type: "merge", item: i.id, other, version: i.version })
            }
          >
            تأیید یکسان بودن وسیله
          </button>
        )}
      </details>
      {i.status !== "delivered" && (
        <label>
          دلیل {r ? "لغو رزرو" : "رزرو"} (داخلی)
          <input value={reason} onChange={(e) => set(e.target.value)} />
        </label>
      )}
      {r && current && i.status === "reserved" && (
        <div className="row">
          <button className="light" onClick={() => open(current.id)}>
            {current.code} · {current.owner?.name}
          </button>
          {owns(current, user.id) && (
            <>
              <button
                disabled={!reason.trim()}
                onClick={() =>
                  run({
                    type: "cancel",
                    ticket: current.id,
                    version: current.version,
                    reservation: r.id,
                    reason,
                  })
                }
              >
                لغو رزرو
              </button>
              <button
                onClick={() =>
                  run({
                    type: "deliver",
                    ticket: current.id,
                    version: current.version,
                    reservation: r.id,
                    reason: "",
                  })
                }
              >
                ثبت تحویل
              </button>
            </>
          )}
        </div>
      )}
      <h2>مقایسه با گزارش‌های مسافران</h2>
      {!matches.length && <p>گزارش مشابهی پیدا نشد.</p>}
      <div className="fields">
        {matches.map(({ c, why }) => (
          <section className="grid gap-2 rounded-xl bg-slate-50 p-4" key={c.id}>
            <strong>
              {c.code} · {c.vehicle} · {time(c.ended)}
            </strong>
            <p>{c.messages[0]?.content}</p>
            <small>دلیل تطبیق · {why}</small>
            <p>آخرین پیام · {c.messages.at(-1)?.content}</p>
            <button className="light" onClick={() => open(c.id)}>
              مشاهدهٔ گفتگو
            </button>
            {i.status === "free" && (
              <button
                disabled={!owns(c, user.id) || !reason.trim()}
                onClick={() =>
                  run({
                    type: "reserve",
                    ticket: c.id,
                    version: c.version,
                    item: i.id,
                    itemVersion: i.version,
                    reason,
                  })
                }
              >
                رزرو برای این مسافر
              </button>
            )}
          </section>
        ))}
      </div>
    </article>
  );
}
export function Items(props: Panel) {
  const [code, search] = useState("");
  const [car, vehicle] = useState("");
  const [kind, filter] = useState("");
  const [status, change] = useState("");
  const [adding, add] = useState(false);
  const rows = props.data?.items.filter(
    (i) =>
      (!status || i.status === status) &&
      i.reports.some(
        (x) =>
          x.code.toLowerCase().includes(code.toLowerCase().trim()) &&
          x.vehicle.includes(car.trim()) &&
          (!kind || kind === x.kind),
      ),
  );
  return (
    <section className="grid gap-5">
      <div className="row justify-between">
        <h1>وسایل پیداشده</h1>
        <button onClick={() => add(!adding)}>
          {adding ? "انصراف" : "ثبت وسیله"}
        </button>
      </div>
      {adding && (
        <article>
          <Editor {...props} done={() => add(false)} />
        </article>
      )}
      <div className="fields">
        <input
          aria-label="کد گزارش"
          placeholder="کد گزارش راننده"
          onChange={(e) => search(e.target.value)}
        />
        <input
          aria-label="ماشین"
          placeholder="ماشین یا پلاک"
          onChange={(e) => vehicle(e.target.value)}
        />
        <select aria-label="نوع وسیله" onChange={(e) => filter(e.target.value)}>
          <option value="">همهٔ وسایل</option>
          <Options />
        </select>
        <select aria-label="وضعیت" onChange={(e) => change(e.target.value)}>
          <option value="">همهٔ وضعیت‌ها</option>
          <Options values={availability} />
        </select>
      </div>
      {rows?.length === 0 && <p>وسیله‌ای پیدا نشد.</p>}
      {rows?.map((item) => (
        <RecordCard {...props} item={item} key={item.id + ":" + item.status} />
      ))}
    </section>
  );
}
