import { SearchX } from "lucide-react";
import { Button, EmptyState, Spinner } from "../../design-system";

const pane =
  "flex-1 place-content-center rounded-panel border border-line bg-surface";

export function UnopenedCase({
  missing,
  back,
}: {
  missing: boolean;
  back: () => void;
}) {
  if (!missing)
    return (
      <div className={`grid min-h-40 place-items-center ${pane}`}>
        <Spinner size={24} label="در حال دریافت" />
      </div>
    );
  return (
    <EmptyState Icon={SearchX} title="این پرونده پیدا نشد." className={pane}>
      <Button variant="secondary" onClick={back}>
        بازگشت به فهرست
      </Button>
    </EmptyState>
  );
}
