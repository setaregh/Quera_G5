import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { listCases } from "@/features/support/api/support-api";
import { supportKeys } from "@/features/support/constants/query-keys";
import type { CaseView } from "@/features/support/types/case-list";
import { REFRESH_EVERY } from "@/lib/query-client";

export function useCaseList(view: CaseView) {
  const { token } = useSession();
  return useQuery({
    queryKey: supportKeys.list(view),
    queryFn: () => listCases(token, view),
    refetchInterval: REFRESH_EVERY,
    placeholderData: keepPreviousData,
  });
}
