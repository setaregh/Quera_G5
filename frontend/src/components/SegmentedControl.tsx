import { Button } from "./ui/button";

export function SegmentedControl<Value extends string>({
  label,
  options,
  value,
  change,
}: {
  label: string;
  options: { value: Value; label: string }[];
  value: Value;
  change: (value: Value) => void;
}) {
  return (
    <div
      className="flex gap-1.5 rounded-control bg-neutral-bg p-1"
      role="group"
      aria-label={label}
    >
      {options.map((option) => (
        <Button
          key={option.value}
          variant="secondary"
          size="sm"
          className="flex-1 px-1.5! whitespace-nowrap"
          aria-pressed={option.value === value}
          onClick={() => change(option.value)}
        >
          {option.label}
        </Button>
      ))}
    </div>
  );
}
