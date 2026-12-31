import type { ReactNode } from "react";
import { ArrowRight } from "lucide-react";
import { Button } from "../../design-system";
import { types, type Ticket } from "../../shared/workflow";
import { CaseStatusBadge } from "./CaseStatusBadge";
import { kindIcons } from "./kindIcons";
import { SupporterIcon } from "./SupporterIcon";

export function ChatHeader({
  ticket: c,
  headingId,
  pageHeading,
  back,
  actions,
}: {
  ticket: Ticket;
  headingId: string;
  pageHeading: boolean;
  back?: () => void;
  actions?: ReactNode;
}) {
  const Heading = pageHeading ? "h1" : "h2";
  const KindIcon = kindIcons[c.kind];
  return (
    <div className="flex flex-wrap items-center gap-3 border-b border-line pb-4">
      {back && (
        <Button
          variant="quiet"
          className="queue:hidden"
          aria-label="بازگشت به صف"
          onClick={back}
        >
          <ArrowRight size={18} aria-hidden="true" />
        </Button>
      )}
      <span
        className={`grid flex-none place-items-center rounded-control bg-primary-soft text-primary ${pageHeading ? "size-11" : "size-9"} ${back ? "max-queue:hidden" : ""}`}
      >
        <KindIcon size={pageHeading ? 20 : 16} aria-hidden="true" />
      </span>
      <div className="min-w-0 flex-auto leading-normal">
        <Heading
          className={`font-bold ${pageHeading ? "text-page" : "text-base"}`}
          id={headingId}
          tabIndex={-1}
          data-case-heading
        >
          {types[c.kind]} · <bdi>{c.code}</bdi>
        </Heading>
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
