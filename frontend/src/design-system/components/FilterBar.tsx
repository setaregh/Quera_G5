import type { ReactNode } from "react";

export function FilterBar({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <search className="grid gap-3" aria-label={label}>
      {children}
    </search>
  );
}
