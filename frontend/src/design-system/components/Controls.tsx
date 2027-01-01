import type { ComponentProps } from "react";
import { ChevronDown } from "lucide-react";

const control =
  "w-full min-w-0 rounded-control border border-field bg-surface font-normal placeholder:text-muted placeholder:opacity-100 placeholder-shown:[direction:rtl] enabled:not-focus:hover:border-control/50 focus:border-primary/50 focus:ring-2 focus:ring-primary/15 focus:outline-hidden!";

const heights = {
  default: "min-h-10 py-2 text-base",
  small: "min-h-9 py-1.5 text-base queue:text-sm",
};

export function Input({
  insetIcon = false,
  small = false,
  ...props
}: ComponentProps<"input"> & { insetIcon?: boolean; small?: boolean }) {
  return (
    <input
      {...props}
      className={`${control} ${heights[small ? "small" : "default"]} ${insetIcon ? "px-9" : "px-3"}`}
    />
  );
}

export function Select({
  small = false,
  ...props
}: ComponentProps<"select"> & { small?: boolean }) {
  return (
    <span className="relative grid items-center">
      <select
        {...props}
        className={`${control} ${heights[small ? "small" : "default"]} cursor-pointer appearance-none ps-3 pe-9`}
      />
      <ChevronDown
        className="pointer-events-none absolute end-3 text-muted"
        size={16}
        aria-hidden="true"
      />
    </span>
  );
}

export function TextArea(props: ComponentProps<"textarea">) {
  return (
    <textarea {...props} className={`${control} ${heights.default} px-3`} />
  );
}
