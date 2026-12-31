import { Button, Field, Input, Select } from "../../../design-system";
import { useId, useState } from "react";
import type { Item, Report, Run } from "../../../shared/workflow";
import { Options } from "../../../shared/components/Options";

type ReportEditorProps = {
  report?: Report;
  item?: Item;
  run: Run;
  disabled: boolean;
  done: () => void;
};

export function ReportEditor({
  report,
  item,
  run,
  disabled,
  done,
}: ReportEditorProps) {
  const titleId = useId();
  const requiredId = useId();
  const Heading = report ? "h3" : "h2";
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
      aria-labelledby={titleId}
      aria-describedby={requiredId}
      onSubmit={async (e) => {
        e.preventDefault();
        if (disabled) return;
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
      <Heading
        className={`font-bold ${report ? "text-base" : "text-section"}`}
        id={titleId}
      >
        {report ? (
          <>
            ویرایش <bdi>{report.code}</bdi>
          </>
        ) : (
          "ثبت گزارش راننده"
        )}
      </Heading>
      <p id={requiredId}>همهٔ فیلدها الزامی هستند.</p>
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(220px,100%),1fr))] gap-3">
        <Field label="نوع وسیله">
          <Select name="kind" required defaultValue={report?.kind}>
            <Options />
          </Select>
        </Field>
        {Object.entries(fields).map(([key, title]) => (
          <Field key={key} label={title}>
            <Input
              name={key}
              required
              dir={key === "found" ? undefined : "auto"}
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
          </Field>
        ))}
      </div>
      <Button type="submit" disabled={disabled}>
        ذخیرهٔ گزارش
      </Button>
    </form>
  );
}
