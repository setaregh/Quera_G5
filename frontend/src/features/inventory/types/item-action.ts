import type { Kind } from "@/features/cases/types/case";

export type ReportFields = {
  vehicle: string;
  kind: Kind;
  place: string;
  found: string;
  mark: string;
  description: string;
};

export type Reported = { code: string; item: string };

export type ReportAction =
  | { type: "report"; fields: ReportFields }
  | { type: "edit"; report: string; itemVersion: number; fields: ReportFields }
  | { type: "merge"; item: string; other: string };

export type ReservationAction = { ticket: string } & (
  | { type: "reserve"; item: string; reason: string; seen: string }
  | { type: "cancel"; reservation: string; reason: string }
  | { type: "deliver"; reservation: string }
);

export type InventoryAction = ReportAction | ReservationAction;

export type RunInventoryAction = (action: InventoryAction) => Promise<boolean>;
