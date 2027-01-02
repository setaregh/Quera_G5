import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center leading-normal font-medium",
  {
    variants: {
      variant: {
        neutral: "bg-neutral-bg text-neutral-text",
        info: "bg-info-bg text-info-text",
        assistant: "bg-assistant-bg text-assistant-text",
        warning: "bg-warning-bg text-warning-text",
        success: "bg-success-bg text-success-text",
      },
      size: {
        default: "rounded-lg px-2.5 py-1 text-sm",
        sm: "rounded-md px-1.5 py-px text-xs",
      },
    },
    defaultVariants: { variant: "neutral", size: "default" },
  },
);

export type BadgeProps = ComponentProps<"span"> &
  VariantProps<typeof badgeVariants>;

export function Badge({ variant, size, className, ...props }: BadgeProps) {
  return (
    <span
      data-slot="badge"
      className={cn(badgeVariants({ variant, size }), className)}
      {...props}
    />
  );
}
