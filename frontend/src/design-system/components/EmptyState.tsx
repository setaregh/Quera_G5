import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

export function EmptyState({
  Icon,
  title,
  children,
  className = "",
}: {
  Icon: LucideIcon;
  title: string;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`grid justify-items-center gap-2 p-6 text-center text-sm text-muted ${className}`}
    >
      <span className="grid size-10 place-items-center rounded-full bg-primary-soft text-primary">
        <Icon size={18} aria-hidden="true" />
      </span>
      <p className="font-medium text-ink">{title}</p>
      {children}
    </div>
  );
}
