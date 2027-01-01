import type { ReactNode } from "react";

export function InlineAlert({
  tone = "error",
  children,
}: {
  tone?: "error" | "warning";
  children: ReactNode;
}) {
  const colors =
    tone === "error"
      ? "bg-error-bg text-error-text"
      : "bg-warning-bg text-warning-text";
  return (
    <p
      className={`rounded-control px-3 py-2 text-sm ${colors}`}
      role={tone === "error" ? "alert" : undefined}
    >
      {children}
    </p>
  );
}
