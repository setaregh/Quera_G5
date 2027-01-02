import type { Kind } from "@/features/cases/types/case";
import type { StaffCase } from "./staff-case";

export type Queue = "waiting" | "mine" | "closed";

export type CaseView = {
  queue: Queue;
  code: string;
  kind: Kind | "";
  page: number;
};

export type CaseListPage = {
  page: number;
  cases: StaffCase[];
  more: boolean;
  total: number;
};
