import type { ReactNode } from "react";
import { Label } from "./label";

export function Field({
  label,
  children,
}: {
  label: ReactNode;
  children: ReactNode;
}) {
  return (
    <Label data-slot="field" className="grid gap-1">
      <span>{label}</span>
      {children}
    </Label>
  );
}
