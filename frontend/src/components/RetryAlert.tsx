import { cn } from "@/lib/utils";
import { Alert } from "./ui/alert";
import { Button } from "./ui/button";

export function RetryAlert({
  error,
  retry,
  className,
}: {
  error: string;
  retry: () => void;
  className?: string;
}) {
  return (
    <div className={cn("grid gap-3", className)}>
      <Alert>{error}</Alert>
      <Button variant="outline" onClick={retry}>
        تلاش دوباره
      </Button>
    </div>
  );
}
