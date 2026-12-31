import type { ReactNode } from "react";

type StatusTone = "neutral" | "info" | "warning" | "success" | "error";
const tones = {
  neutral: "bg-neutral-bg text-neutral-text",
  info: "bg-info-bg text-info-text",
  warning: "bg-warning-bg text-warning-text",
  success: "bg-success-bg text-success-text",
  error: "bg-error-bg text-error-text",
};

export function StatusBadge({
  tone,
  children,
}: {
  tone: StatusTone;
  children: ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-control px-2 py-1 text-sm leading-[1.45] font-bold ${tones[tone]}`}
    >
      {children}
    </span>
  );
}
