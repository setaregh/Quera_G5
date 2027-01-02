import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { Empty, EmptyMedia, EmptyTitle } from "./ui/empty";

export function EmptyState({
  Icon,
  title,
  children,
  className,
}: {
  Icon: LucideIcon;
  title: string;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <Empty className={className}>
      <EmptyMedia>
        <Icon size={18} aria-hidden="true" />
      </EmptyMedia>
      <EmptyTitle>{title}</EmptyTitle>
      {children}
    </Empty>
  );
}
