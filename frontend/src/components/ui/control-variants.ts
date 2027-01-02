import { cva } from "class-variance-authority";

export const controlVariants = cva(
  "w-full min-w-0 rounded-control border border-field bg-surface px-3 font-normal placeholder:text-muted placeholder:opacity-100 placeholder-shown:[direction:rtl] enabled:not-focus:hover:border-control/50 focus:border-primary/50 focus:ring-2 focus:ring-primary/15 focus:outline-hidden!",
  {
    variants: {
      controlSize: {
        default: "min-h-10 py-2 text-base",
        sm: "min-h-9 py-1.5 text-base queue:text-sm",
      },
    },
    defaultVariants: { controlSize: "default" },
  },
);
