import type { ReactNode } from "react";

type StatusTone = keyof typeof tones;
const tones = {
  neutral: "bg-neutral-bg text-neutral-text",
  info: "bg-info-bg text-info-text",
  assistant: "bg-assistant-bg text-assistant-text",
  warning: "bg-warning-bg text-warning-text",
  success: "bg-success-bg text-success-text",
  error: "bg-error-bg text-error-text",
};

export function StatusBadge({
  tone,
  small = false,
  children,
}: {
  tone: StatusTone;
  small?: boolean;
  children: ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center leading-normal font-medium ${small ? "rounded-md px-1.5 py-px text-xs" : "rounded-lg px-2.5 py-1 text-sm"} ${tones[tone]}`}
    >
      {children}
    </span>
  );
}
