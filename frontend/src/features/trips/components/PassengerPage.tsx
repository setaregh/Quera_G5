import { useQueryClient } from "@tanstack/react-query";
import { passengerKeys } from "@/features/trips/constants/query-keys";
import { useChat } from "@/features/trips/hooks/useChat";
import { usePassengerActions } from "@/features/trips/hooks/usePassengerActions";
import { usePassengerCases } from "@/features/trips/hooks/usePassengerCases";
import { useReplyStream } from "@/features/trips/hooks/useReplyStream";
import { placeOf } from "@/features/trips/utils/passenger-place";
import { useReadError } from "@/hooks/useReadError";
import { caseFocusView, useViewFocus } from "@/hooks/useViewFocus";
import { go, useAddress } from "@/lib/address";
import { Trips } from "./Trips";

export function PassengerPage() {
  const client = useQueryClient();
  const { openCase, page } = placeOf(useAddress());
  const list = usePassengerCases(page);
  const chat = useChat(openCase);
  const listError = useReadError(list);
  const chatError = useReadError(chat);
  const actions = usePassengerActions(openCase, (ticket) =>
    go(`/cases/${ticket}`, { replace: true }),
  );
  useReplyStream(chat.data);
  const current =
    chat.data ?? list.data?.cases.find(({ id }) => id === openCase);
  useViewFocus(caseFocusView(current?.id));

  return (
    <Trips
      list={list.data}
      ready={!list.isPlaceholderData}
      current={current}
      missing={chat.data === null}
      listError={listError}
      chatError={chatError}
      retry={() =>
        void client.invalidateQueries({ queryKey: passengerKeys.cases })
      }
      actionError={actions.error}
      run={actions.run}
    />
  );
}
