import { useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { listItems } from "@/features/inventory/api/inventory-api";
import {
  firstItemView,
  TYPING_PAUSE,
} from "@/features/inventory/constants/item-list";
import { inventoryKeys } from "@/features/inventory/constants/query-keys";
import { useDebounced } from "@/hooks/useDebounced";
import { errorText } from "@/lib/http/http-error";

export function useItemSearch(typed: string) {
  const { token } = useSession();
  const code = useDebounced(typed, TYPING_PAUSE);
  const view = { ...firstItemView, code };
  const { data, error, isFetching, refetch } = useQuery({
    queryKey: inventoryKeys.list(view),
    queryFn: () => listItems(token, view),
    enabled: Boolean(code) && code === typed,
  });
  const searching = Boolean(typed) && (code !== typed || isFetching);
  const answered = Boolean(typed) && !searching;
  return {
    searching,
    problem: answered && error ? errorText(error) : "",
    retry: () => void refetch(),
    notFound: answered && !error && !data?.items.length,
    found: answered && !error ? data?.items.at(0) : undefined,
  };
}
