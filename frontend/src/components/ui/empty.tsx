import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export function Empty({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      data-slot="empty"
      className={cn(
        "grid justify-items-center gap-2 p-6 text-center text-sm text-muted",
        className,
      )}
      {...props}
    />
  );
}

export function EmptyMedia({ className, ...props }: ComponentProps<"span">) {
  return (
    <span
      data-slot="empty-media"
      className={cn(
        "grid size-10 place-items-center rounded-full bg-primary-soft text-primary",
        className,
      )}
      {...props}
    />
  );
}

export function EmptyTitle({ className, ...props }: ComponentProps<"p">) {
  return (
    <p
      data-slot="empty-title"
      className={cn("font-medium text-ink", className)}
      {...props}
    />
  );
}
