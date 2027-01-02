import { useQueryClient } from "@tanstack/react-query";
import { useSession } from "@/features/auth/hooks/useSession";
import { supportKeys } from "@/features/support/constants/query-keys";
import { useCase } from "@/features/support/hooks/useCase";
import { useCaseList } from "@/features/support/hooks/useCaseList";
import { useOperators } from "@/features/support/hooks/useOperators";
import { useSummary } from "@/features/support/hooks/useSummary";
import { useSupportActions } from "@/features/support/hooks/useSupportActions";
import {
  caseViewHref,
  caseViewOf,
} from "@/features/support/utils/case-address";
import { useReadError } from "@/hooks/useReadError";
import { caseFocusView, useViewFocus } from "@/hooks/useViewFocus";
import { go, goBack, useAddress } from "@/lib/address";
import { Support } from "./Support";

export function SupportPage({ openItem }: { openItem: (id: string) => void }) {
  const { user } = useSession();
  const client = useQueryClient();
  const { path, query } = useAddress();
  const selected = path[0] === "cases" ? (path[1] ?? "") : "";
  const view = caseViewOf(query);
  const list = useCaseList(view);
  const opened = useCase(selected);
  const summary = useSummary(selected);
  const operators = useOperators();
  const errors = {
    list: useReadError(list),
    ticket: useReadError(opened),
    summary: useReadError(summary),
    staff: useReadError(operators),
  };
  const { run, error } = useSupportActions();

  const found =
    opened.data ?? list.data?.cases.find(({ id }) => id === selected);
  const ticket = found && { ...found, summary: summary.data };
  useViewFocus(caseFocusView(ticket?.id));

  return (
    <Support
      user={user}
      view={view}
      changeView={(next) =>
        go(caseViewHref(selected ? ["cases", selected] : ["cases"], next), {
          replace: next.code !== view.code,
        })
      }
      list={list.data}
      ready={!list.isPlaceholderData}
      selected={selected}
      ticket={ticket}
      missing={opened.data === null}
      staff={operators.data}
      errors={errors}
      retry={() => void client.invalidateQueries({ queryKey: supportKeys.all })}
      run={run}
      actionError={error}
      open={(id) => go(caseViewHref(["cases", id], view))}
      back={() => goBack(caseViewHref(["cases"], view))}
      openItem={openItem}
    />
  );
}
