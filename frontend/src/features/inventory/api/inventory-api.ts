import { ITEMS_PER_PAGE } from "@/features/inventory/constants/item-list";
import type { Vehicle } from "@/features/inventory/types/item";
import type {
  ItemListPage,
  ItemView,
} from "@/features/inventory/types/item-view";
import type {
  ServerItem,
  ServerItemDetail,
} from "@/features/inventory/types/server-item";
import { toItem, toItemDetails } from "@/features/inventory/utils/to-item";
import { get, getPage } from "@/lib/http/client";

export async function listItems(
  token: string,
  view: ItemView,
): Promise<ItemListPage> {
  const { rows, total } = await getPage<ServerItem>("items", token, {
    limit: ITEMS_PER_PAGE,
    offset: (view.page - 1) * ITEMS_PER_PAGE,
    tracking_code: view.code.trim() || undefined,
    vehicle: view.vehicle.trim() || undefined,
    item_type: view.kind || undefined,
    status: view.status || undefined,
  });
  return { items: rows.map(toItem), total };
}

export async function getItem(token: string, id: string) {
  return toItemDetails(await get<ServerItemDetail>(`items/${id}`, token));
}

export async function findVehicles(token: string, query: string) {
  const { vehicles } = await get<{ vehicles: Vehicle[] }>("vehicles", token, {
    query,
  });
  return vehicles;
}
