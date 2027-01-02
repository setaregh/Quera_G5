import { useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { getItem } from "@/features/inventory/api/inventory-api";
import { inventoryKeys } from "@/features/inventory/constants/query-keys";
import { useSaving } from "@/hooks/useSaving";
import { nullIfMissing } from "@/lib/http/http-error";
import { REFRESH_EVERY } from "@/lib/query-client";

export function useItem(id: string) {
  const { token } = useSession();
  const saving = useSaving();
  return useQuery({
    queryKey: inventoryKeys.item(id),
    queryFn: () => nullIfMissing(getItem(token, id)),
    enabled: Boolean(id),
    refetchInterval: saving ? false : REFRESH_EVERY,
  });
}
