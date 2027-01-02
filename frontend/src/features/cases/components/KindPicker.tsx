import { useId } from "react";
import { kindNames } from "@/features/cases/constants/kinds";
import type { Kind } from "@/features/cases/types/case";
import { kindIcons } from "@/features/cases/constants/kind-icons";

export function KindPicker({
  kind,
  choose,
}: {
  kind: Kind;
  choose: (kind: Kind) => void;
}) {
  const name = useId();
  return (
    <fieldset className="min-w-0">
      <legend className="mb-1 text-sm font-medium">نوع وسیله</legend>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(6.5rem,1fr))] gap-2">
        {(Object.keys(kindNames) as Kind[]).map((value) => {
          const Icon = kindIcons[value];
          return (
            <label
              key={value}
              className="flex min-h-10 cursor-pointer items-center gap-2 rounded-control border border-field bg-surface px-3 text-sm hover:bg-canvas has-checked:border-primary/50 has-checked:bg-primary-soft has-checked:font-medium has-checked:text-primary-ink has-focus-visible:ring-2 has-focus-visible:ring-primary/30"
            >
              <input
                type="radio"
                className="sr-only"
                name={name}
                value={value}
                checked={kind === value}
                onChange={() => choose(value)}
              />
              <Icon className="flex-none" size={16} aria-hidden="true" />
              {kindNames[value]}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
