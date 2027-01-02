import {
  LONGEST_PART,
  summaryParts,
} from "@/features/support/constants/summary";
import { Field } from "@/components/ui/field";
import { Textarea } from "@/components/ui/textarea";
import type { SummaryText } from "@/features/support/types/summary";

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
        {summaryParts.map(({ name, label }) => (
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
  return summaryParts.map(({ name, label, rows }) => (
    <Field key={name} label={label}>
      <Textarea
        dir="auto"
        rows={rows}
        maxLength={LONGEST_PART}
        required={name === "details"}
        value={text[name]}
        onChange={(event) => change({ ...text, [name]: event.target.value })}
      />
    </Field>
  ));
}
