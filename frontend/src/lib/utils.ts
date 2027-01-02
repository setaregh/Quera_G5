import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

const merge = extendTailwindMerge({
  extend: {
    theme: { text: ["page", "section"], radius: ["control", "panel"] },
  },
});

export const cn = (...classes: ClassValue[]) => merge(clsx(classes));
