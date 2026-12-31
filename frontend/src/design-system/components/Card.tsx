import type { ComponentProps } from "react";

export function Card({ className = "", ...props }: ComponentProps<"article">) {
  return (
    <article
      {...props}
      className={`min-w-0 rounded-panel border border-line bg-surface p-[clamp(16px,3vw,28px)] ${className}`}
    />
  );
}
