import { useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { keepNewest } from "@/features/cases/utils/keep-newest";
import { getChat } from "@/features/trips/api/passenger-api";
import { passengerKeys } from "@/features/trips/constants/query-keys";
import { nullIfMissing } from "@/lib/http/http-error";
import { REFRESH_EVERY } from "@/lib/query-client";

export function useChat(id: string) {
  const { token } = useSession();
  return useQuery({
    queryKey: passengerKeys.chat(id),
    queryFn: () => nullIfMissing(getChat(token, id)),
    enabled: Boolean(id),
    refetchInterval: REFRESH_EVERY,
    structuralSharing: keepNewest,
  });
}
