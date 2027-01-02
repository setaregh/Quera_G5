import { useInventoryActions } from "@/features/inventory/hooks/useInventoryActions";
import { useViewFocus } from "@/hooks/useViewFocus";
import { go } from "@/lib/address";
import { Items } from "./Items";

export function InventoryPage({
  openCase,
}: {
  openCase: (id: string) => void;
}) {
  const { run, error, saved, reset } = useInventoryActions((reported) => {
    if (reported) go(`/items/${reported.item}`, { replace: true });
  });
  useViewFocus("inventory");
  return (
    <Items
      run={run}
      actionError={error}
      reported={saved}
      clearReported={reset}
      openCase={openCase}
    />
  );
}
