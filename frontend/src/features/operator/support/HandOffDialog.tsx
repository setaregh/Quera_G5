import { useRef } from "react";
import {
  ConfirmDialog,
  Field,
  InlineAlert,
  Select,
} from "../../../design-system";
import type { Staff } from "../../../shared/workflow";

export function HandOffDialog({
  code,
  colleagues,
  chosen,
  choose,
  error,
  handOff,
  onClose,
}: {
  code: string;
  colleagues: Staff[];
  chosen: string;
  choose: (id: string) => void;
  error: string;
  handOff: () => Promise<boolean>;
  onClose: () => void;
}) {
  const select = useRef<HTMLSelectElement>(null);
  return (
    <ConfirmDialog
      title={`واگذاری پروندهٔ ${code}`}
      confirmLabel="واگذار شود"
      error={error}
      disabled={!chosen}
      firstField={select}
      onConfirm={handOff}
      onClose={onClose}
    >
      <Field label="واگذاری به">
        <Select
          ref={select}
          value={chosen}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="">انتخاب همکار</option>
          {colleagues.map((x) => (
            <option key={x.id} value={x.id}>
              {x.name}
            </option>
          ))}
        </Select>
      </Field>
      {!colleagues.length && (
        <InlineAlert tone="warning">همکار دیگری برای واگذاری نیست.</InlineAlert>
      )}
      <p className="text-sm text-muted">
        بعد از واگذاری، فقط همکار شما می‌تواند پاسخ بدهد، وسیله رزرو کند یا
        پرونده را ببندد. رزرو و تاریخچه حفظ می‌شوند.
      </p>
    </ConfirmDialog>
  );
}
