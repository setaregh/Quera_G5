import { CASES_PER_PAGE } from "@/features/trips/constants/paging";
import type { ChatAction } from "@/features/cases/types/chat-action";
import type {
  OpenCaseAction,
  OpenedCase,
} from "@/features/trips/types/passenger-action";
import type { PassengerCaseList } from "@/features/trips/types/passenger-case-list";
import type {
  PassengerCase,
  PassengerChat,
} from "@/features/trips/types/server-case";
import type { Trip } from "@/features/trips/types/trip";
import { toChat, toTicket } from "@/features/trips/utils/to-ticket";
import { get, post, type Params } from "@/lib/http/client";

export const listTrips = (token: string) => get<Trip[]>("trips", token);

async function requestCases(token: string, filters: Params) {
  const found = await get<PassengerCase[]>("cases", token, filters);
  return found.map(toTicket);
}

export async function listCases(
  token: string,
  page: number,
): Promise<PassengerCaseList> {
  const found = await requestCases(token, {
    limit: CASES_PER_PAGE + 1,
    offset: (page - 1) * CASES_PER_PAGE,
  });
  return {
    cases: found.slice(0, CASES_PER_PAGE),
    more: found.length > CASES_PER_PAGE,
  };
}

export const listTripCases = (
  token: string,
  trip: string,
  limit: number,
  offset: number,
) =>
  requestCases(token, {
    trip_id: trip,
    limit,
    offset,
  });

export async function getChat(token: string, id: string) {
  return toChat(await get<PassengerChat>(`cases/${id}`, token));
}

const askAssistant = (token: string, id: string) =>
  post(`cases/${id}/reply`, token);

export async function openCase(
  token: string,
  action: OpenCaseAction,
  id: string,
): Promise<OpenedCase> {
  const { id: ticket } = await post<{ id: string }>("cases", token, {
    trip_id: action.trip,
    item_type: action.kind,
    summary: action.text,
    client_message_id: id,
  });
  try {
    await askAssistant(token, ticket);
    return { ticket, replyFailed: false };
  } catch {
    return { ticket, replyFailed: true };
  }
}

export async function changeChat(
  token: string,
  action: ChatAction,
  id: string,
) {
  const path = `cases/${action.ticket}`;
  switch (action.type) {
    case "send":
      await post(`${path}/messages`, token, {
        client_message_id: id,
        content: action.text,
      });
      return;
    case "retry":
      await askAssistant(token, action.ticket);
      return;
    case "stop":
      await post(`${path}/stop`, token);
      return;
    case "escalate":
      await post(`${path}/operator-request`, token, {
        client_action_id: id,
      });
  }
}
