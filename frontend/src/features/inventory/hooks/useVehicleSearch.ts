import { useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { findVehicles } from "@/features/inventory/api/inventory-api";
import { TYPING_PAUSE } from "@/features/inventory/constants/item-list";
import { inventoryKeys } from "@/features/inventory/constants/query-keys";
import { useDebounced } from "@/hooks/useDebounced";
import { errorText } from "@/lib/http/http-error";

const SHORTEST_QUERY = 3;
const lettersAndDigits = /[\p{L}\p{N}]/gu;

export function useVehicleSearch(typed: string, active: boolean) {
  const { token } = useSession();
  const query = useDebounced(typed, TYPING_PAUSE);
  const ready =
    active && (typed.match(lettersAndDigits)?.length ?? 0) >= SHORTEST_QUERY;
  const { data, error, isFetching, refetch } = useQuery({
    queryKey: inventoryKeys.vehicles(query),
    queryFn: () => findVehicles(token, query),
    enabled: ready && query === typed,
  });
  const searching = ready && (query !== typed || isFetching);
  const answered = ready && !searching;
  return {
    searching,
    vehicles: answered && !error ? data : undefined,
    problem: answered && error ? errorText(error) : "",
    retry: () => void refetch(),
  };
}
