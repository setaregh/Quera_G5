import type { ReactNode } from "react";

const tones = {
  error: "bg-error-bg text-error-text",
  warning: "bg-warning-bg text-warning-text",
  success: "bg-success-bg text-success-text",
};

export function InlineAlert({
  tone = "error",
  children,
}: {
  tone?: keyof typeof tones;
  children: ReactNode;
}) {
  return (
    <p
      className={`rounded-control px-3 py-2 text-sm ${tones[tone]}`}
      role={
        tone === "error" ? "alert" : tone === "success" ? "status" : undefined
      }
    >
      {children}
    </p>
  );
}
