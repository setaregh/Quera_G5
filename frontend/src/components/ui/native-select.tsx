import type { ComponentProps } from "react";
import type { VariantProps } from "class-variance-authority";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { controlVariants } from "./control-variants";

export function NativeSelect({
  controlSize,
  className,
  ...props
}: ComponentProps<"select"> & VariantProps<typeof controlVariants>) {
  return (
    <span
      data-slot="native-select-wrapper"
      className="relative grid items-center"
    >
      <select
        data-slot="native-select"
        className={cn(
          controlVariants({ controlSize }),
          "cursor-pointer appearance-none ps-3 pe-9",
          className,
        )}
        {...props}
      />
      <ChevronDown
        className="pointer-events-none absolute end-3 text-muted"
        size={16}
        aria-hidden="true"
      />
    </span>
  );
}
