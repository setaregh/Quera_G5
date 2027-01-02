import type { ReactNode } from "react";
import { ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { kindNames } from "@/features/cases/constants/kinds";
import type { Ticket } from "@/features/cases/types/case";
import { CaseStatusBadge } from "./CaseStatusBadge";
import { kindIcons } from "@/features/cases/constants/kind-icons";
import { SupporterIcon } from "./SupporterIcon";

export function ChatHeader({
  ticket: c,
  headingId,
  back,
  backLabel,
  codeAction,
  actions,
}: {
  ticket: Ticket;
  headingId: string;
  back?: () => void;
  backLabel: string;
  codeAction?: ReactNode;
  actions?: ReactNode;
}) {
  const KindIcon = kindIcons[c.kind];
  return (
    <div className="flex flex-wrap items-center gap-3 border-b border-line pb-4">
      {back && (
        <Button
          variant="secondary"
          className="queue:hidden"
          aria-label={backLabel}
          onClick={back}
        >
          <ArrowRight size={18} aria-hidden="true" />
        </Button>
      )}
      <span
        className={`grid size-9 flex-none place-items-center rounded-control bg-primary-soft text-primary ${back ? "max-queue:hidden" : ""}`}
      >
        <KindIcon size={16} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-auto leading-normal">
        <div className="flex flex-wrap items-center gap-x-2">
          <h2
            className="text-base font-bold"
            id={headingId}
            tabIndex={-1}
            data-case-heading
          >
            {kindNames[c.kind]} · <bdi>{c.code}</bdi>
          </h2>
          {codeAction}
        </div>
        {c.owner && (
          <small className="flex items-center gap-1 text-sm text-muted">
            <SupporterIcon
              className="flex-none text-primary"
              size={16}
              aria-hidden="true"
            />
            <span className="sr-only">کارشناس: </span>
            <bdi>{c.owner.name}</bdi>
          </small>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <CaseStatusBadge status={c.status} />
        {actions}
      </div>
    </div>
  );
}
