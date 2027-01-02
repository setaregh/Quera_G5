import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export function Skeleton({ className, ...props }: ComponentProps<"span">) {
  return (
    <span
      data-slot="skeleton"
      className={cn(
        "block animate-pulse rounded-control bg-neutral-bg motion-reduce:animate-none",
        className,
      )}
      {...props}
    />
  );
}
