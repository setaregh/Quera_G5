import { useRef } from "react";
import { Search, X } from "lucide-react";
import { Input } from "./ui/input";

export function SearchInput({
  label,
  placeholder,
  maxLength,
  value,
  change,
}: {
  label: string;
  placeholder: string;
  maxLength: number;
  value: string;
  change: (value: string) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <span className="relative grid items-center [&_input::-webkit-search-cancel-button]:hidden">
      <Search
        className="pointer-events-none absolute start-3 text-muted"
        size={16}
        aria-hidden="true"
      />
      <Input
        controlSize="sm"
        className="px-9"
        ref={input}
        type="search"
        dir="rtl"
        aria-label={label}
        maxLength={maxLength}
        placeholder={placeholder}
        value={value}
        onChange={(event) => change(event.target.value)}
      />
      {value && (
        <button
          type="button"
          className="absolute end-1.5 grid size-7 cursor-pointer place-items-center rounded-lg text-muted hover:bg-neutral-bg hover:text-ink"
          aria-label="پاک کردن جست‌وجو"
          onClick={() => {
            change("");
            input.current?.focus();
          }}
        >
          <X size={14} aria-hidden="true" />
        </button>
      )}
    </span>
  );
}
