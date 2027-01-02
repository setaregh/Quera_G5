import { useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { getSummary } from "@/features/support/api/summary-api";
import { supportKeys } from "@/features/support/constants/query-keys";
import { nullIfMissing } from "@/lib/http/http-error";
import { REFRESH_EVERY } from "@/lib/query-client";

export function useSummary(ticket: string) {
  const { token } = useSession();
  return useQuery({
    queryKey: supportKeys.summary(ticket),
    queryFn: () => nullIfMissing(getSummary(token, ticket)),
    enabled: Boolean(ticket),
    refetchInterval: REFRESH_EVERY,
  });
}
