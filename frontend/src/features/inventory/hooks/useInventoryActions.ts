import { useSession } from "@/features/auth/hooks/useSession";
import { changeReport } from "@/features/inventory/api/report-api";
import { changeReservation } from "@/features/inventory/api/reservation-api";
import { inventoryKeys } from "@/features/inventory/constants/query-keys";
import type {
  InventoryAction,
  Reported,
} from "@/features/inventory/types/item-action";
import { supportKeys } from "@/features/support/constants/query-keys";
import { useAction } from "@/hooks/useAction";

export function useInventoryActions(
  onSaved: (reported: Reported | undefined) => void,
) {
  const { token } = useSession();
  return useAction({
    execute: async (action: InventoryAction, id) => {
      if (!("ticket" in action)) return changeReport(token, action, id);
      await changeReservation(token, action, id);
    },
    refresh: [inventoryKeys.all, supportKeys.all],
    onSaved,
  });
}
