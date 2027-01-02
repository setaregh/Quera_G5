import { useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { listOperators } from "@/features/support/api/support-api";
import { supportKeys } from "@/features/support/constants/query-keys";
import { REFRESH_EVERY } from "@/lib/query-client";

export function useOperators() {
  const { token } = useSession();
  return useQuery({
    queryKey: supportKeys.operators,
    queryFn: () => listOperators(token),
    staleTime: Infinity,
    refetchInterval: ({ state }) => (state.data ? false : REFRESH_EVERY),
  });
}
