import { expect, it } from "vitest";
import {
  clockOf,
  dayOf,
  daysToChoose,
  toInstant,
} from "@/features/inventory/utils/found-time";

it("reads and writes the time of Tehran", () => {
  const at = new Date("2026-12-01T21:15:00Z");
  expect([dayOf(at), clockOf(at)]).toEqual(["2026-12-02", "00:45"]);
  expect(toInstant("2026-12-02", "00:45")).toBe("2026-12-01T21:15:00.000Z");
});

it("offers the last days by their Persian names and keeps an older day", () => {
  const now = new Date("2027-01-02T09:00:00Z");
  const days = daysToChoose(now, "2026-01-15");
  expect(days[0]).toEqual({
    value: "2027-01-02",
    label: expect.stringMatching(/^امروز، .*دی/),
  });
  expect(days[1]).toEqual({
    value: "2027-01-01",
    label: expect.stringMatching(/^دیروز، /),
  });
  expect(days.at(-1)?.value).toBe("2026-01-15");
  expect(daysToChoose(now, "2027-01-01")).toHaveLength(days.length - 1);
});
