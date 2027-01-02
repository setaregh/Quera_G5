import { useState } from "react";
import { Archive, ArrowLeftRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { User } from "@/features/auth/types/session";
import type { RunSupportAction } from "@/features/support/types/support-action";
import type { Staff, StaffCase } from "@/features/support/types/staff-case";
import { CloseCaseDialog } from "./CloseCaseDialog";
import { HandOffDialog } from "./HandOffDialog";

export function CaseActions({
  c,
  user,
  run,
  staff,
  staffError,
  error,
}: {
  c: StaffCase;
  user: User;
  run: RunSupportAction;
  staff?: Staff[];
  staffError: string;
  error: string;
}) {
  const ref = { ticket: c.id };
  const [open, show] = useState<"handoff" | "close">();
  const [to, assign] = useState("");
  const [reason, explain] = useState("");
  const hide = () => show(undefined);
  return (
    <div className="grid grid-cols-2 gap-2">
      <Button
        variant="outline"
        aria-haspopup="dialog"
        onClick={() => show("handoff")}
      >
        <ArrowLeftRight size={16} aria-hidden="true" />
        واگذاری
      </Button>
      <Button
        variant="destructive-outline"
        aria-haspopup="dialog"
        onClick={() => show("close")}
      >
        <Archive size={16} aria-hidden="true" />
        بستن پرونده
      </Button>
      {open === "handoff" && (
        <HandOffDialog
          code={c.code}
          colleagues={staff?.filter(({ id }) => id !== user.id)}
          readError={staffError}
          error={error}
          chosen={to}
          choose={assign}
          handOff={() => run({ ...ref, type: "handoff", to })}
          onClose={hide}
        />
      )}
      {open === "close" && (
        <CloseCaseDialog
          code={c.code}
          error={error}
          reason={reason}
          explain={explain}
          closeCase={() => run({ ...ref, type: "close", text: reason })}
          onClose={hide}
        />
      )}
    </div>
  );
}
