import type { Trip } from "@/features/trips/types/trip";

const format = (value: string, options: Intl.DateTimeFormatOptions) =>
  new Date(value).toLocaleString("fa-IR", {
    timeZone: "Asia/Tehran",
    ...options,
  });
const day = (value: string) => format(value, { dateStyle: "medium" });
const clock = (value: string) => format(value, { timeStyle: "short" });

export function TripTime({ trip }: { trip: Trip }) {
  const { started_at: start, ended_at: end } = trip;
  const sameDay = day(start) === day(end);
  return (
    <span className="text-xs text-muted">
      <time dateTime={start}>
        {day(start)}، {clock(start)}
      </time>{" "}
      تا{" "}
      <time dateTime={end}>
        {!sameDay && `${day(end)}، `}
        {clock(end)}
      </time>
    </span>
  );
}
