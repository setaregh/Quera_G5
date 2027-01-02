import { useSession } from "@/features/auth/hooks/useSession";
import { changeChat, openCase } from "@/features/trips/api/passenger-api";
import { passengerKeys } from "@/features/trips/constants/query-keys";
import type {
  OpenedCase,
  PassengerAction,
} from "@/features/trips/types/passenger-action";
import { useAction } from "@/hooks/useAction";

const REPLY_FAILED = "گزارش ثبت شد. دریافت پاسخ دستیار را دوباره امتحان کنید.";

export function usePassengerActions(
  shownCase: string,
  onOpened: (ticket: string) => void,
) {
  const { token } = useSession();
  const { run, error, saved } = useAction({
    execute: async (
      action: PassengerAction,
      id,
    ): Promise<OpenedCase | undefined> => {
      if (action.type === "open") return openCase(token, action, id);
      await changeChat(token, action, id);
    },
    refresh: [passengerKeys.cases, passengerKeys.trips],
    onSaved: (opened) => {
      if (opened) onOpened(opened.ticket);
    },
  });
  const replyFailed = saved?.replyFailed && saved.ticket === shownCase;
  return { run, error: error || (replyFailed ? REPLY_FAILED : "") };
}
