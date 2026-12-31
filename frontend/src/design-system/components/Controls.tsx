import type { ComponentProps } from "react";

const control =
  "min-h-10 w-full min-w-0 rounded-control border border-control bg-surface py-2 text-base font-normal placeholder:text-muted placeholder:opacity-100";

export function Input({
  insetIcon = false,
  ...props
}: ComponentProps<"input"> & { insetIcon?: boolean }) {
  return (
    <input {...props} className={`${control} ${insetIcon ? "px-9" : "px-3"}`} />
  );
}

export function Select(props: ComponentProps<"select">) {
  return <select {...props} className={`${control} px-3`} />;
}

export function TextArea(props: ComponentProps<"textarea">) {
  return <textarea {...props} className={`${control} px-3`} />;
}
