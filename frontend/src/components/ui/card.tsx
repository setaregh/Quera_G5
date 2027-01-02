import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

export function Card({ className, ...props }: ComponentProps<"article">) {
  return (
    <article
      data-slot="card"
      className={cn(
        "min-w-0 rounded-panel border border-line bg-surface p-[clamp(16px,3vw,28px)]",
        className,
      )}
      {...props}
    />
  );
}
