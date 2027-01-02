import { CloudOff, SearchX } from "lucide-react";
import { EmptyPane } from "./EmptyPane";
import { Button } from "./ui/button";
import { Spinner } from "./ui/spinner";

export function PendingPane({
  missing,
  missingTitle,
  error,
  retry,
  back,
}: {
  missing: boolean;
  missingTitle: string;
  error: string;
  retry: () => void;
  back: () => void;
}) {
  const goBack = (
    <Button variant="outline" onClick={back}>
      بازگشت به فهرست
    </Button>
  );
  if (missing)
    return (
      <EmptyPane Icon={SearchX} title={missingTitle}>
        {goBack}
      </EmptyPane>
    );
  if (error)
    return (
      <div role="alert" className="contents">
        <EmptyPane Icon={CloudOff} title={error}>
          <div className="flex flex-wrap justify-center gap-2">
            <Button onClick={retry}>تلاش دوباره</Button>
            {goBack}
          </div>
        </EmptyPane>
      </div>
    );
  return (
    <div className="grid min-h-40 flex-1 place-items-center rounded-panel border border-line bg-surface">
      <Spinner size={24} label="در حال دریافت" />
    </div>
  );
}
