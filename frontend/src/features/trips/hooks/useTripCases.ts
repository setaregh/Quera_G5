import { useInfiniteQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { listTripCases } from "@/features/trips/api/passenger-api";
import { FIRST_CASES, REST_AT_ONCE } from "@/features/trips/constants/paging";
import { passengerKeys } from "@/features/trips/constants/query-keys";
import type { Trip } from "@/features/trips/types/trip";
import { errorText } from "@/lib/http/http-error";

export function useTripCases(trip: Trip, expanded: boolean) {
  const { token } = useSession();
  const {
    data,
    error,
    isFetching,
    isFetchingNextPage,
    fetchNextPage,
    refetch,
  } = useInfiniteQuery({
    queryKey: passengerKeys.tripCases(trip.id),
    queryFn: ({ pageParam: { limit, offset } }) =>
      listTripCases(token, trip.id, limit, offset),
    initialPageParam: { limit: FIRST_CASES, offset: 0 },
    getNextPageParam: (last, _, { limit, offset }) =>
      last.length === limit
        ? { limit: REST_AT_ONCE, offset: offset + limit }
        : undefined,
    enabled: expanded && trip.case_count > 0,
  });
  const found = new Map(data?.pages.flat().map((c) => [c.id, c]));
  return {
    cases: [...found.values()],
    loading: isFetching && !data,
    loadingRest: isFetchingNextPage,
    error: error && !isFetching ? errorText(error) : "",
    refresh: () => void refetch(),
    loadRest: async () => !(await fetchNextPage()).isError,
  };
}
