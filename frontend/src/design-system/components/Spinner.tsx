import { LoaderCircle } from "lucide-react";

export function Spinner({
  size = 16,
  label,
}: {
  size?: number;
  label?: string;
}) {
  return (
    <span className="inline-flex flex-none items-center text-primary">
      <LoaderCircle
        className="animate-spin motion-reduce:animate-none"
        size={size}
        aria-hidden="true"
      />
      {label && <span className="sr-only">{label}</span>}
    </span>
  );
}
