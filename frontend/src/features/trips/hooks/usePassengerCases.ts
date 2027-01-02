import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { listCases } from "@/features/trips/api/passenger-api";
import { passengerKeys } from "@/features/trips/constants/query-keys";
import { REFRESH_EVERY } from "@/lib/query-client";

export function usePassengerCases(page: number) {
  const { token } = useSession();
  return useQuery({
    queryKey: passengerKeys.list(page),
    queryFn: () => listCases(token, page),
    refetchInterval: REFRESH_EVERY,
    placeholderData: keepPreviousData,
  });
}
