import { useId } from "react";
import { History, Info } from "lucide-react";
import { Button } from "@/components/ui/button";
import { TextSkeleton } from "@/components/TextSkeleton";
import { Card } from "@/components/ui/card";
import type { User } from "@/features/auth/types/session";
import { owns } from "@/features/cases/utils/owns";
import type { Staff, StaffCase } from "@/features/support/types/staff-case";
import type { RunSupportAction } from "@/features/support/types/support-action";
import { CaseActions } from "./CaseActions";
import { CaseFacts } from "./CaseFacts";
import { CaseHistory } from "./CaseHistory";
import { CaseItems } from "./CaseItems";
import { CaseNotes } from "./CaseNotes";

export function CaseDetails({
  c,
  user,
  run,
  staff,
  staffError,
  actionError,
  openItem,
}: {
  c: StaffCase;
  user: User;
  run: RunSupportAction;
  staff?: Staff[];
  staffError: string;
  actionError: string;
  openItem: (id: string) => void;
}) {
  const headingId = useId();
  const ref = { ticket: c.id };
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
              staff={staff}
              staffError={staffError}
              error={actionError}
            />
          )}
          {c.held.length > 0 && <CaseItems held={c.held} openItem={openItem} />}
          {c.loading ? (
            <TextSkeleton label="در حال دریافت جزئیات" />
          ) : (
            <>
              <hr className="border-line" />
              <CaseNotes c={c} user={user} run={run} />
              <hr className="border-line" />
              <h3 className="flex items-center gap-2 font-medium">
                <History
                  className="text-primary"
                  size={18}
                  aria-hidden="true"
                />
                تاریخچه
              </h3>
              <CaseHistory history={c.history} />
            </>
          )}
        </div>
      </Card>
    </div>
  );
}
