import { Lock, Pencil } from "lucide-react";
import { Button } from "@/components/ui/button";
import { formatTime } from "@/lib/format-time";
import { CopyCode } from "@/components/CopyCode";
import { vehicleName } from "@/features/inventory/utils/item-names";
import type { ItemReport } from "@/features/inventory/types/item";

export function ReportDetails({
  report,
  edit,
}: {
  report: ItemReport;
  edit: () => void;
}) {
  const facts = [
    { title: "ماشین", value: vehicleName(report.vehicle) },
    { title: "پلاک", value: report.vehicle.plate },
    { title: "راننده", value: report.driver },
    { title: "محل", value: report.place },
    {
      title: "زمان",
      value: <time dateTime={report.found}>{formatTime(report.found)}</time>,
    },
    { title: "ثبت‌کننده", value: report.by },
  ];
  return (
    <section className="grid gap-2" aria-label={`گزارش ${report.code}`}>
      <div className="flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-medium">
          گزارش <bdi>{report.code}</bdi>
          <CopyCode code={report.code} />
        </h3>
        <Button
          variant="secondary"
          size="icon"
          aria-label={`ویرایش گزارش ${report.code}`}
          title="ویرایش گزارش"
          onClick={edit}
        >
          <Pencil size={14} aria-hidden="true" />
        </Button>
      </div>
      <p
        className="rounded-control bg-canvas px-3 py-2 text-sm wrap-anywhere whitespace-pre-wrap"
        dir="auto"
      >
        {report.description}
      </p>
      <dl className="divide-y divide-line/60 text-sm">
        {facts.map(({ title, value }) => (
          <div key={title} className="flex justify-between gap-3 py-1.5">
            <dt className="flex-none text-muted">{title}</dt>
            <dd className="min-w-0 text-end font-medium wrap-anywhere">
              <bdi>{value}</bdi>
            </dd>
          </div>
        ))}
      </dl>
      {report.mark && (
        <div className="grid gap-1 rounded-control bg-warning-bg px-3 py-2 text-sm text-warning-text">
          <strong className="flex items-center gap-1.5 font-medium">
            <Lock size={14} aria-hidden="true" />
            نشانهٔ خصوصی، فقط برای کارشناس‌ها
          </strong>
          <p className="wrap-anywhere" dir="auto">
            {report.mark}
          </p>
        </div>
      )}
    </section>
  );
}
