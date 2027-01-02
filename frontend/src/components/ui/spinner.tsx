import { LoaderCircle } from "lucide-react";
import { cn } from "@/lib/utils";

export function Spinner({
  size = 16,
  label,
  className,
}: {
  size?: number;
  label?: string;
  className?: string;
}) {
  return (
    <span
      data-slot="spinner"
      className={cn(
        "inline-flex flex-none items-center text-primary",
        className,
      )}
    >
      <LoaderCircle
        className="animate-spin motion-reduce:animate-none"
        size={size}
        aria-hidden="true"
      />
      {label && <span className="sr-only">{label}</span>}
    </span>
  );
}
