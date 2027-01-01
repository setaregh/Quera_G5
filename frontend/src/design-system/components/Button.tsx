import type { ComponentProps } from "react";

type ButtonProps = ComponentProps<"button"> & {
  variant?:
    "primary" | "secondary" | "quiet" | "soft" | "danger" | "danger-outline";
  size?: "default" | "compact" | "icon";
};

const variants = {
  primary: "border-transparent bg-primary text-white",
  secondary: "border-field bg-surface text-ink enabled:hover:bg-canvas",
  quiet: "border-transparent bg-neutral-bg text-ink",
  soft: "border-transparent bg-primary-soft text-primary-ink",
  danger: "border-transparent bg-danger text-white",
  "danger-outline":
    "border-error-text/20 bg-surface text-danger enabled:hover:bg-canvas",
};

const sizes = {
  default: "min-h-9 rounded-lg px-4 py-1.5 compact-controls:px-3",
  compact: "min-h-8 rounded-lg px-2.5 py-1",
  icon: "size-7 rounded-lg",
};

export function Button({
  variant = "primary",
  size = "default",
  type = "button",
  className = "",
  ...props
}: ButtonProps) {
  return (
    <button
      {...props}
      type={type}
      className={`inline-flex cursor-pointer items-center justify-center gap-2 border text-center text-sm font-medium enabled:hover:brightness-95 disabled:cursor-not-allowed disabled:opacity-[.52] aria-pressed:bg-selected aria-pressed:text-white ${variants[variant]} ${sizes[size]} ${className}`}
    />
  );
}
