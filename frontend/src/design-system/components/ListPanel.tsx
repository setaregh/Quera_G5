import { useId, type ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

export function ListPanel({
  Icon,
  title,
  heading: Heading = "h2",
  status,
  filters,
  children,
}: {
  Icon: LucideIcon;
  title: string;
  heading?: "h1" | "h2";
  status?: ReactNode;
  filters?: ReactNode;
  children: ReactNode;
}) {
  const headingId = useId();
  return (
    <section
      className="@container grid min-w-0 rounded-panel border border-line bg-surface max-queue:group-data-[detail=true]:hidden sticky-queue:sticky sticky-queue:top-4 sticky-queue:flex sticky-queue:max-h-[calc(100dvh-2rem)] sticky-queue:flex-col sticky-queue:overflow-hidden"
      aria-labelledby={headingId}
    >
      <div className="grid gap-3 p-5">
        <div className="flex min-h-11 flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <Heading
            className="flex items-center gap-2 text-base font-bold"
            id={headingId}
            tabIndex={Heading === "h1" ? -1 : undefined}
          >
            <Icon className="text-primary" size={18} aria-hidden="true" />
            {title}
          </Heading>
          <p role="status" className="text-sm text-muted">
            {status}
          </p>
        </div>
        {filters}
      </div>
      {children}
    </section>
  );
}

export function ListPanelBody({ children }: { children: ReactNode }) {
  return (
    <div className="border-t border-line py-3 ps-5 sticky-queue:min-h-0 sticky-queue:flex-1 sticky-queue:overflow-x-hidden sticky-queue:overflow-y-auto scrollbar-soft">
      <div className="grid w-[calc(100cqw-2.5rem)] content-start gap-1">
        {children}
      </div>
    </div>
  );
}
