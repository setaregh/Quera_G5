import type { ItemView } from "@/features/inventory/types/item-view";

export const ITEMS_PER_PAGE = 20;
export const LONGEST_CODE = 20;
export const LONGEST_VEHICLE = 128;
export const TYPING_PAUSE = 300;

export const firstItemView: ItemView = {
  code: "",
  vehicle: "",
  kind: "",
  status: "",
  page: 1,
};
