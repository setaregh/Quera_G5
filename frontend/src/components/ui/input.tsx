import type { ComponentProps } from "react";
import type { VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";
import { controlVariants } from "./control-variants";

export function Input({
  controlSize,
  className,
  ...props
}: ComponentProps<"input"> & VariantProps<typeof controlVariants>) {
  return (
    <input
      data-slot="input"
      className={cn(controlVariants({ controlSize }), className)}
      {...props}
    />
  );
}
