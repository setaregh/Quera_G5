import { Button, Card } from "../../../design-system";
import { useId } from "react";
import { History, Info } from "lucide-react";
import { owns, type StaffCase } from "../../../shared/workflow";
import type { OperatorPanelProps } from "../types";
import { CaseActions } from "./CaseActions";
import { CaseFacts } from "./CaseFacts";
import { CaseHistory } from "./CaseHistory";
import { CaseItems } from "./CaseItems";
import { CaseNotes } from "./CaseNotes";

export function CaseDetails({
  c,
  user,
  run,
  data,
  actionError,
  openItem,
}: OperatorPanelProps & {
  c: StaffCase;
  actionError: string;
  openItem: (id: string) => void;
}) {
  const headingId = useId();
  const ref = { ticket: c.id, version: c.version };
  return (
    <div className="@container min-w-0 panes:min-h-0">
      <Card
        className="relative h-full p-5! pe-0! scrollbar-soft panes:overflow-y-auto"
        aria-labelledby={headingId}
      >
        <div className="grid w-[calc(100cqw-2.5rem-2px)] gap-4">
          <h2
            className="flex min-h-11 items-center gap-2 text-base font-bold"
            id={headingId}
          >
            <Info className="text-primary" size={18} aria-hidden="true" />
            جزئیات پرونده
          </h2>
          <CaseFacts c={c} />
          {c.status === "waiting" && (
            <Button onClick={() => run({ ...ref, type: "accept" })}>
              قبول پرونده
            </Button>
          )}
          {owns(c, user.id) && (
            <CaseActions
              c={c}
              user={user}
              run={run}
              staff={data?.staff}
              error={actionError}
            />
          )}
          {c.held.length > 0 && <CaseItems held={c.held} openItem={openItem} />}
          <hr className="border-line" />
          <CaseNotes c={c} user={user} run={run} />
          <hr className="border-line" />
          <h3 className="flex items-center gap-2 font-medium">
            <History className="text-primary" size={18} aria-hidden="true" />
            تاریخچه
          </h3>
          <CaseHistory history={c.history} />
        </div>
      </Card>
    </div>
  );
}
