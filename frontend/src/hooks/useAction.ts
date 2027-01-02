import {
  useMutation,
  useQueryClient,
  type QueryKey,
} from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { useAddress } from "@/lib/address";
import { attemptOf } from "@/lib/attempts";
import { rememberFocus } from "@/lib/focus";
import { errorText, isRefused } from "@/lib/http/http-error";

type Attempt<Action> = { action: Action; id: string; page: string };

export function useAction<Action extends object, Result>({
  execute,
  refresh,
  onSaved,
}: {
  execute: (action: Action, id: string) => Promise<Result>;
  refresh: readonly QueryKey[];
  onSaved?: (result: Result) => void;
}) {
  const client = useQueryClient();
  const { user } = useSession();
  const page = useAddress().path.join("/");
  const { mutateAsync, data, error, variables, reset } = useMutation({
    mutationFn: ({ action, id }: Attempt<Action>) => execute(action, id),
    onSettled: () => {
      for (const queryKey of refresh)
        void client.invalidateQueries({ queryKey });
    },
  });

  async function run(action: Action) {
    if (client.isMutating()) return false;
    rememberFocus();
    const { id, finish } = attemptOf(user.id, action);
    try {
      const result = await mutateAsync({ action, id, page });
      finish();
      onSaved?.(result);
      return true;
    } catch (failure) {
      if (isRefused(failure)) finish();
      return false;
    }
  }

  return {
    run,
    reset,
    saved: data,
    error: error && variables?.page === page ? errorText(error) : "",
  };
}
