import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const alertVariants = cva("rounded-control px-3 py-2 text-sm", {
  variants: {
    variant: {
      destructive: "bg-error-bg text-error-text",
      warning: "bg-warning-bg text-warning-text",
      success: "bg-success-bg text-success-text",
    },
  },
  defaultVariants: { variant: "destructive" },
});

const roles = {
  destructive: "alert",
  warning: undefined,
  success: "status",
} as const;

export function Alert({
  variant,
  className,
  ...props
}: ComponentProps<"div"> & VariantProps<typeof alertVariants>) {
  return (
    <div
      data-slot="alert"
      role={roles[variant ?? "destructive"]}
      className={cn(alertVariants({ variant }), className)}
      {...props}
    />
  );
}
