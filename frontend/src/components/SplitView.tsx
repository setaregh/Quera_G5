import type { ReactNode } from "react";

export function SplitView({
  list,
  showDetail,
  children,
}: {
  list: ReactNode;
  showDetail: boolean;
  children: ReactNode;
}) {
  return (
    <div
      className="group grid items-start gap-4 queue:grid-cols-[22rem_minmax(0,1fr)] panes:h-[calc(100dvh-7rem)] panes:grid-rows-[minmax(0,1fr)] panes:items-stretch"
      data-detail={showDetail}
    >
      {list}
      <div
        className="@container flex min-w-0 flex-col gap-4 panes:min-h-0 max-queue:group-data-[detail=false]:hidden"
        data-queue-detail
      >
        {children}
      </div>
    </div>
  );
}
