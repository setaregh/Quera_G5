import type { Kind } from "@/features/cases/types/case";
import type { FoundItem } from "./item";

export type ItemView = {
  code: string;
  vehicle: string;
  kind: Kind | "";
  status: FoundItem["status"] | "";
  page: number;
};

export type ItemListPage = { items: FoundItem[]; total: number };
