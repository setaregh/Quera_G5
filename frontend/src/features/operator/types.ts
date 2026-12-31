import type { User } from "../../shared/api";
import type { Run, Section, Snapshot } from "../../shared/workflow";

export type OperatorPanelProps = {
  data?: Extract<Snapshot, { role: "operator" }>;
  user: User;
  run: Run;
  open: (id: string) => void;
  missing?: Section[];
};
