import { Car, Clock, IdCard, RectangleEllipsis, UserRound } from "lucide-react";
import { formatTime } from "@/lib/format-time";
import type { StaffCase } from "@/features/support/types/staff-case";

export function CaseFacts({ c }: { c: StaffCase }) {
  const facts = [
    { Icon: UserRound, title: "مسافر", value: c.passenger },
    { Icon: Car, title: "ماشین", value: c.vehicle.name },
    { Icon: RectangleEllipsis, title: "پلاک", value: c.vehicle.plate },
    { Icon: IdCard, title: "راننده", value: c.vehicle.driver },
    {
      Icon: Clock,
      title: "پایان سفر",
      value: <time dateTime={c.ended}>{formatTime(c.ended)}</time>,
    },
  ];
  return (
    <dl className="divide-y divide-line/60 text-sm">
      {facts.map(({ Icon, title, value }) => (
        <div
          key={title}
          className="grid grid-cols-[auto_auto_1fr] items-center gap-2 py-2"
        >
          <Icon className="text-muted" size={16} aria-hidden="true" />
          <dt className="text-muted">{title}</dt>
          <dd className="min-w-0 text-end font-medium wrap-anywhere">
            <bdi>{value}</bdi>
          </dd>
        </div>
      ))}
    </dl>
  );
}
