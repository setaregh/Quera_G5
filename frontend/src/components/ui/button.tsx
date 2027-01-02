import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex cursor-pointer items-center justify-center gap-2 border text-center text-sm font-medium enabled:hover:brightness-95 disabled:cursor-not-allowed disabled:opacity-[.52] aria-pressed:bg-selected aria-pressed:text-white",
  {
    variants: {
      variant: {
        default: "border-transparent bg-primary text-white",
        outline: "border-field bg-surface text-ink enabled:hover:bg-canvas",
        secondary: "border-transparent bg-neutral-bg text-ink",
        soft: "border-transparent bg-primary-soft text-primary-ink",
        destructive: "border-transparent bg-danger text-white",
        "destructive-outline":
          "border-error-text/20 bg-surface text-danger enabled:hover:bg-canvas",
      },
      size: {
        default: "min-h-9 rounded-lg px-4 py-1.5 compact-controls:px-3",
        sm: "min-h-8 rounded-lg px-2.5 py-1",
        icon: "size-7 rounded-lg",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export function Button({
  variant,
  size,
  type = "button",
  asChild = false,
  className,
  ...props
}: ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : "button";
  return (
    <Comp
      data-slot="button"
      type={type}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  );
}
