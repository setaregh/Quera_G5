import { useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { listTrips } from "@/features/trips/api/passenger-api";
import { passengerKeys } from "@/features/trips/constants/query-keys";

export function useTrips() {
  const { token } = useSession();
  return useQuery({
    queryKey: passengerKeys.trips,
    queryFn: () => listTrips(token),
  });
}
