import type { ComponentProps } from "react";
import { EmptyState } from "./EmptyState";

export function EmptyPane(
  props: Omit<ComponentProps<typeof EmptyState>, "className">,
) {
  return (
    <EmptyState
      {...props}
      className="flex-1 place-content-center rounded-panel border border-line bg-surface"
    />
  );
}
