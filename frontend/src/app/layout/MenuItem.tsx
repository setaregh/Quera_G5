import type { LucideIcon } from "lucide-react";

export function MenuItem({
  Icon,
  label,
  current,
  onClick,
}: {
  Icon: LucideIcon;
  label: string;
  current: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      className="flex min-h-10 cursor-pointer items-center justify-center gap-2 rounded-control px-3 text-muted transition-colors hover:bg-neutral-bg hover:text-ink aria-[current=page]:bg-primary-soft aria-[current=page]:font-bold aria-[current=page]:text-primary-ink"
      aria-current={current ? "page" : undefined}
      onClick={onClick}
    >
      <Icon size={18} aria-hidden="true" />
      {label}
    </button>
  );
}
