const TEHRAN = "Asia/Tehran";
const OFFSET = "+03:30";
const DAY = 24 * 60 * 60 * 1000;
const DAYS_OFFERED = 60;
const names = ["امروز", "دیروز"];

export const dayOf = (at: Date) =>
  at.toLocaleDateString("en-CA", { timeZone: TEHRAN });

export const clockOf = (at: Date) =>
  at.toLocaleTimeString("en-GB", {
    timeZone: TEHRAN,
    hour: "2-digit",
    minute: "2-digit",
  });

export const toInstant = (day: string, clock: string) =>
  new Date(`${day}T${clock}:00${OFFSET}`).toISOString();

export function daysToChoose(now: Date, chosen: string) {
  const days = Array.from({ length: DAYS_OFFERED }, (_, ago) => {
    const at = new Date(now.getTime() - ago * DAY);
    const label = dayLabel(at);
    return {
      value: dayOf(at),
      label: names[ago] ? `${names[ago]}، ${label}` : label,
    };
  });
  if (!chosen || days.some(({ value }) => value === chosen)) return days;
  const at = new Date(toInstant(chosen, "12:00"));
  return [...days, { value: chosen, label: dayLabel(at) }];
}

const dayLabel = (at: Date) =>
  at.toLocaleDateString("fa-IR", {
    timeZone: TEHRAN,
    weekday: "long",
    day: "numeric",
    month: "long",
  });
