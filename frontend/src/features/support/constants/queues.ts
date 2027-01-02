import type { Queue } from "@/features/support/types/case-list";

export const queueNames: Record<Queue, string> = {
  waiting: "منتظر کارشناس",
  mine: "پرونده‌های من",
  closed: "بسته‌شده",
};

export const emptyQueueTexts: Record<Queue, string> = {
  waiting: "پرونده‌ای منتظر کارشناس نیست.",
  mine: "پروندهٔ بازی ندارید.",
  closed: "پروندهٔ بسته‌شده‌ای نیست.",
};

export const queueOptions = Object.entries(queueNames).map(
  ([value, label]) => ({
    value: value as Queue,
    label,
  }),
);
