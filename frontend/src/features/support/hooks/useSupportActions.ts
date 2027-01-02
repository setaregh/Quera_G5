import { useQueryClient } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { inventoryKeys } from "@/features/inventory/constants/query-keys";
import { changeSummary } from "@/features/support/api/summary-api";
import { changeCase } from "@/features/support/api/support-api";
import { supportKeys } from "@/features/support/constants/query-keys";
import type {
  SummaryAction,
  SupportAction,
} from "@/features/support/types/support-action";
import { useAction } from "@/hooks/useAction";

const isForSummary = (action: SupportAction): action is SummaryAction =>
  action.type === "summarize" ||
  action.type === "approve" ||
  action.type === "reject";

export function useSupportActions() {
  const client = useQueryClient();
  const { token } = useSession();
  return useAction({
    execute: async (action: SupportAction, id) => {
      if (!isForSummary(action)) return changeCase(token, action, id);
      const changed = await changeSummary(token, action);
      const queryKey = supportKeys.summary(action.ticket);
      await client.cancelQueries({ queryKey });
      client.setQueryData(queryKey, changed);
    },
    refresh: [supportKeys.all, inventoryKeys.all],
  });
}
