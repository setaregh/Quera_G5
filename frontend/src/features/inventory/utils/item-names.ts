import type { FoundItem, Vehicle } from "@/features/inventory/types/item";

export const codesOf = ({ reports }: FoundItem) =>
  reports.map(({ code }) => code).join(" / ");

export const vehicleName = ({ model, color }: Vehicle) => `${model} ${color}`;
