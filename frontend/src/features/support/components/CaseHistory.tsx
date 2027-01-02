import { eventIcons } from "@/features/support/constants/event-icons";
import { eventNames } from "@/features/support/constants/events";
import type { StaffCase } from "@/features/support/types/staff-case";
import { formatTime } from "@/lib/format-time";

export function CaseHistory({ history }: { history: StaffCase["history"] }) {
  if (!history.length)
    return <p className="text-sm text-muted">هنوز رویدادی ثبت نشده است.</p>;
  return (
    <ol role="list">
      {history.map((event, i) => {
        const Icon = eventIcons[event.type];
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
                {eventNames[event.type]}
                {event.to && ` به ${event.to}`}
              </strong>
              <small className="text-sm text-muted">
                <bdi>{event.actor}</bdi> ·{" "}
                <time dateTime={event.at}>{formatTime(event.at)}</time>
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
