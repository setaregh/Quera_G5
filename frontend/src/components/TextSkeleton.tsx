import { Skeleton } from "./ui/skeleton";

export function TextSkeleton({ label }: { label: string }) {
  return (
    <div role="status" className="grid gap-3 py-2">
      <span className="sr-only">{label}</span>
      <Skeleton className="h-3 w-1/2" />
      <Skeleton className="h-3" />
      <Skeleton className="h-3 w-4/5" />
    </div>
  );
}
