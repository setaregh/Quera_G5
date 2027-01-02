import type { SummaryText } from "@/features/support/types/summary";

export const LONGEST_PART = 4000;

export const summaryParts: {
  name: keyof SummaryText;
  label: string;
  rows: number;
}[] = [
  { name: "details", label: "مشخصات وسیله", rows: 3 },
  { name: "points", label: "نکات مبهم", rows: 2 },
  { name: "question", label: "سؤال پیشنهادی", rows: 2 },
];
