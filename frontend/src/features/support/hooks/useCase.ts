import { useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { keepNewest } from "@/features/cases/utils/keep-newest";
import { getCase } from "@/features/support/api/support-api";
import { supportKeys } from "@/features/support/constants/query-keys";
import { nullIfMissing } from "@/lib/http/http-error";
import { REFRESH_EVERY } from "@/lib/query-client";

export function useCase(id: string) {
  const { token } = useSession();
  return useQuery({
    queryKey: supportKeys.case(id),
    queryFn: () => nullIfMissing(getCase(token, id)),
    enabled: Boolean(id),
    refetchInterval: REFRESH_EVERY,
    structuralSharing: keepNewest,
  });
}
