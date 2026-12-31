import { Footprints } from "lucide-react";

export function Brand({ className = "" }: { className?: string }) {
  return (
    <strong
      className={`flex flex-wrap items-center gap-3 text-xl font-bold ${className}`}
    >
      <Footprints size={32} aria-hidden="true" />
      ردپا
    </strong>
  );
}
