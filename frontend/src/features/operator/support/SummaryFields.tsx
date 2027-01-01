import { Field, TextArea } from "../../../design-system";
import type { SummaryText } from "../../../shared/workflow";

const parts: { name: keyof SummaryText; label: string; rows: number }[] = [
  { name: "details", label: "مشخصات وسیله", rows: 3 },
  { name: "points", label: "نکات مبهم", rows: 2 },
  { name: "question", label: "سؤال پیشنهادی", rows: 2 },
];
const MAX_LENGTH = 4000;

export function SummaryFields({
  text,
  change,
}: {
  text: SummaryText;
  change?: (text: SummaryText) => void;
}) {
  if (!change)
    return (
      <dl className="grid gap-3">
        {parts.map(({ name, label }) => (
          <div key={name} className="grid gap-1">
            <dt className="text-sm font-medium">{label}</dt>
            <dd
              dir="auto"
              className="rounded-control bg-canvas px-3 py-2 text-sm wrap-anywhere whitespace-pre-wrap"
            >
              {text[name] || "—"}
            </dd>
          </div>
        ))}
      </dl>
    );
  return parts.map(({ name, label, rows }) => (
    <Field key={name} label={label}>
      <TextArea
        dir="auto"
        rows={rows}
        maxLength={MAX_LENGTH}
        required={name === "details"}
        value={text[name]}
        onChange={(event) => change({ ...text, [name]: event.target.value })}
      />
    </Field>
  ));
}
