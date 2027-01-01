import { useId, useState } from "react";
import { owns, time, types, type Item } from "../../../shared/workflow";
import type { OperatorPanelProps } from "../types";
import { ItemStatusBadge } from "./ItemStatusBadge";
import {
  Button,
  Card,
  Field,
  InlineAlert,
  Input,
  Select,
} from "../../../design-system";
import { ReportEditor } from "./ReportEditor";

export function ItemCard(props: OperatorPanelProps & { item: Item }) {
  const { item: i, data, run, user, open } = props;
  const headingId = useId();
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
    <Card className="grid gap-4" aria-labelledby={headingId}>
      <div className="flex flex-wrap items-center gap-3 justify-between">
        <h2 className="text-section font-bold" id={headingId}>
          <bdi>{i.reports.map((x) => x.code).join(" / ")}</bdi>
        </h2>
        <ItemStatusBadge status={i.status} />
      </div>
      {i.reports.map((x, index) => (
        <div className="grid gap-2" key={x.code}>
          <strong>
            <bdi>{x.code}</bdi> · {types[x.kind]} · <bdi>{x.vehicle}</bdi>
          </strong>
          <p>
            {x.place} · <time dateTime={x.found}>{time(x.found)}</time> ·{" "}
            {x.description}
          </p>
          <InlineAlert tone="warning">نشانهٔ خصوصی · {x.mark}</InlineAlert>
          <div>
            <Button
              variant="soft"
              aria-expanded={editing === x.code}
              aria-controls={`${headingId}-edit-${index}`}
              aria-label={`${editing === x.code ? "انصراف" : "ویرایش"} · ${x.code}`}
              onClick={() => edit(editing === x.code ? "" : x.code)}
            >
              {editing === x.code ? "انصراف" : "ویرایش"}
            </Button>
          </div>
          <div id={`${headingId}-edit-${index}`} hidden={editing !== x.code}>
            {editing === x.code && (
              <ReportEditor
                item={i}
                report={x}
                run={run}
                disabled={!data}
                done={() => edit("")}
              />
            )}
          </div>
        </div>
      ))}
      <details>
        <summary className="min-h-6 cursor-pointer font-bold">
          ادغام گزارش تکراری
        </summary>
        <Field label="گزارش تکراری">
          <Select value={other} onChange={(e) => merge(e.target.value)}>
            <option value="">انتخاب گزارش</option>
            {data?.items
              .filter((x) => x.id !== i.id)
              .map((x) => (
                <option key={x.id} value={x.id}>
                  {x.reports.map((r) => r.code).join(" / ")}
                </option>
              ))}
          </Select>
        </Field>
        {r && data?.items.find((x) => x.id === other)?.reservation ? (
          <InlineAlert>ابتدا یکی از دو رزرو فعال باید لغو شود.</InlineAlert>
        ) : (
          <Button
            disabled={!other}
            onClick={() =>
              run({ type: "merge", item: i.id, other, version: i.version })
            }
          >
            تأیید یکسان بودن وسیله
          </Button>
        )}
      </details>
      {i.status !== "delivered" && (
        <Field label={r ? "دلیل لغو رزرو (داخلی)" : "دلیل رزرو (داخلی)"}>
          {" "}
          <Input value={reason} onChange={(e) => set(e.target.value)} />
        </Field>
      )}
      {r && current && i.status === "reserved" && (
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="soft" onClick={() => open(current.id)}>
            <span>
              <bdi>{current.code}</bdi> · {current.owner?.name}
            </span>
          </Button>
          {owns(current, user.id) && (
            <>
              <Button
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
              </Button>
              <Button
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
              </Button>
            </>
          )}
        </div>
      )}
      <h3 className="font-bold">مقایسه با گزارش‌های مسافران</h3>
      {!matches.length && <p>گزارش مشابهی پیدا نشد.</p>}
      <ul
        className="grid grid-cols-[repeat(auto-fit,minmax(min(220px,100%),1fr))] gap-3"
        role="list"
        aria-label="گزارش‌های مشابه"
      >
        {matches.map(({ c, why }) => (
          <li className="grid gap-2 rounded-xl bg-slate-50 p-4" key={c.id}>
            <h4 className="font-bold" id={`${headingId}-match-${c.id}`}>
              <bdi>{c.code}</bdi> · <bdi>{c.vehicle.name}</bdi> ·{" "}
              <bdi>{c.vehicle.plate}</bdi> ·{" "}
              <time dateTime={c.ended}>{time(c.ended)}</time>
            </h4>
            <p>{c.messages[0]?.content}</p>
            <small className="text-muted">دلیل تطبیق · {why}</small>
            <p>آخرین پیام · {c.messages.at(-1)?.content}</p>
            <Button
              variant="soft"
              onClick={() => open(c.id)}
              aria-describedby={`${headingId}-match-${c.id}`}
            >
              مشاهدهٔ گفتگو
            </Button>
            {i.status === "free" && (
              <Button
                aria-describedby={`${headingId}-match-${c.id}`}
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
              </Button>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}
