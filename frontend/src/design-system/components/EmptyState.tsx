import type { ReactNode } from "react";

export function EmptyState({
  title,
  children,
  className = "",
}: {
  title: string;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`grid justify-items-start gap-2 p-6 text-muted ${className}`}
    >
      <p className="font-bold text-ink">{title}</p>
      {children}
    </div>
  );
}
