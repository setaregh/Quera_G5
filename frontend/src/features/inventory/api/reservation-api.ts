import type { ReservationAction } from "@/features/inventory/types/item-action";
import { post } from "@/lib/http/client";

function requestFor(action: ReservationAction): [string, object] {
  switch (action.type) {
    case "reserve":
      return [
        "",
        {
          item_id: action.item,
          reserve_reason: action.reason,
          last_seen_message_id: action.seen,
        },
      ];
    case "cancel":
      return [`/${action.reservation}/cancel`, { reason: action.reason }];
    case "deliver":
      return [`/${action.reservation}/deliver`, {}];
  }
}

export async function changeReservation(
  token: string,
  action: ReservationAction,
  id: string,
) {
  const [path, body] = requestFor(action);
  await post(`cases/${action.ticket}/reservations${path}`, token, {
    client_action_id: id,
    ...body,
  });
}
