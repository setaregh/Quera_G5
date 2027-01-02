import { createLucideIcon } from "lucide-react";

export const SupporterIcon = createLucideIcon("supporter", [
  ["circle", { cx: "12", cy: "9", r: "3.5", key: "head" }],
  ["path", { d: "M5.5 11.5V8.5a6.5 6.5 0 0 1 13 0v3", key: "headband" }],
  ["path", { d: "M18.5 11.5c0 1.7-1 2.5-2.5 2.5", key: "microphone" }],
  ["path", { d: "M19 22a7 7 0 0 0-14 0", key: "shoulders" }],
]);
