import type { ItemView } from "@/features/inventory/types/item-view";

const all = ["inventory"] as const;

export const inventoryKeys = {
  all,
  list: (view: ItemView) => [...all, "items", view] as const,
  item: (id: string) => [...all, "item", id] as const,
  vehicles: (query: string) => ["vehicles", query] as const,
};
