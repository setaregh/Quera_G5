import {
  Archive,
  ArrowLeftRight,
  Bookmark,
  BookmarkX,
  Headset,
  PackageCheck,
  UserCheck,
  type LucideIcon,
} from "lucide-react";
import {
  events,
  time,
  type EventType,
  type StaffCase,
} from "../../../shared/workflow";

const icons: Record<EventType, LucideIcon> = {
  operator_requested: Headset,
  accepted: UserCheck,
  handed_off: ArrowLeftRight,
  reserved: Bookmark,
  reservation_cancelled: BookmarkX,
  delivered: PackageCheck,
  closed: Archive,
};

export function CaseHistory({ history }: { history: StaffCase["history"] }) {
  if (!history.length)
    return <p className="text-sm text-muted">هنوز رویدادی ثبت نشده است.</p>;
  return (
    <ol role="list">
      {history.map((event, i) => {
        const Icon = icons[event.type];
        return (
          <li
            key={i}
            className="relative flex gap-3 pb-4 before:absolute before:start-4 before:top-9 before:bottom-0 before:w-0.5 before:bg-message-own last:before:hidden"
          >
            <span className="grid size-9 flex-none place-items-center rounded-full bg-message-own text-primary">
              <Icon size={16} aria-hidden="true" />
            </span>
            <div className="min-w-0">
              <strong className="block text-sm font-medium">
                {events[event.type]}
                {event.to && ` به ${event.to}`}
              </strong>
              <small className="text-sm text-muted">
                <bdi>{event.actor}</bdi> ·{" "}
                <time dateTime={event.at}>{time(event.at)}</time>
              </small>
              {event.reason && (
                <p
                  className="mt-1.5 rounded-control bg-canvas px-3 py-1.5 text-sm wrap-anywhere whitespace-pre-wrap"
                  dir="auto"
                >
                  {event.reason}
                </p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
