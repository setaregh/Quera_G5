import { useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { listItems } from "@/features/inventory/api/inventory-api";
import { inventoryKeys } from "@/features/inventory/constants/query-keys";
import type { ItemView } from "@/features/inventory/types/item-view";
import { useSaving } from "@/hooks/useSaving";
import { REFRESH_EVERY } from "@/lib/query-client";

export function useItemList(view: ItemView) {
  const { token } = useSession();
  const saving = useSaving();
  return useQuery({
    queryKey: inventoryKeys.list(view),
    queryFn: () => listItems(token, view),
    refetchInterval: saving ? false : REFRESH_EVERY,
  });
}
