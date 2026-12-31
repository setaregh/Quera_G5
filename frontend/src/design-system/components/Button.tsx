import type { ComponentProps } from "react";

type ButtonProps = ComponentProps<"button"> & {
  variant?: "primary" | "secondary" | "quiet" | "soft";
  size?: "default" | "compact";
};

const variants = {
  primary: "border-transparent bg-primary text-white",
  secondary: "border-control bg-surface text-ink",
  quiet: "border-transparent bg-neutral-bg text-ink",
  soft: "border-transparent bg-primary-soft text-primary-ink",
};

const sizes = {
  default: "min-h-10 rounded-control px-4 py-2 compact-controls:px-3",
  compact: "min-h-8 rounded-lg px-2 py-1 text-sm",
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
      className={`inline-flex cursor-pointer items-center justify-center gap-2 border text-center font-bold enabled:hover:brightness-95 disabled:cursor-not-allowed disabled:opacity-[.52] aria-pressed:bg-selected aria-pressed:text-white aria-pressed:underline aria-pressed:underline-offset-4 ${variants[variant]} ${sizes[size]} ${className}`}
    />
  );
}
