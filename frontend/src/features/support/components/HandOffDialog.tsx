import { useRef } from "react";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Field } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import { Alert } from "@/components/ui/alert";
import { NativeSelect } from "@/components/ui/native-select";
import type { Staff } from "@/features/support/types/staff-case";

export function HandOffDialog({
  code,
  colleagues,
  readError,
  chosen,
  choose,
  error,
  handOff,
  onClose,
}: {
  code: string;
  colleagues?: Staff[];
  readError: string;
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
        <NativeSelect
          ref={select}
          value={chosen}
          aria-busy={!colleagues && !readError}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="">انتخاب همکار</option>
          {colleagues?.map((x) => (
            <option key={x.id} value={x.id}>
              {x.name}
            </option>
          ))}
        </NativeSelect>
      </Field>
      {!colleagues && !readError && (
        <p role="status" className="flex items-center gap-2 text-sm text-muted">
          <Spinner />
          در حال دریافت فهرست همکاران…
        </p>
      )}
      {!colleagues && readError && <Alert>{readError}</Alert>}
      {colleagues?.length === 0 && (
        <Alert variant="warning">همکار دیگری برای واگذاری نیست.</Alert>
      )}
      <p className="text-sm text-muted">
        بعد از واگذاری، فقط همکار شما می‌تواند پاسخ بدهد، وسیله رزرو کند یا
        پرونده را ببندد. رزرو و تاریخچه حفظ می‌شوند.
      </p>
    </ConfirmDialog>
  );
}
