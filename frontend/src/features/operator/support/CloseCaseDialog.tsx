import { useRef } from "react";
import { ConfirmDialog, Field, TextArea } from "../../../design-system";

export function CloseCaseDialog({
  code,
  reason,
  explain,
  error,
  closeCase,
  onClose,
}: {
  code: string;
  reason: string;
  explain: (reason: string) => void;
  error: string;
  closeCase: () => Promise<boolean>;
  onClose: () => void;
}) {
  const reasonBox = useRef<HTMLTextAreaElement>(null);
  return (
    <ConfirmDialog
      danger
      title={`بستن پروندهٔ ${code} بدون تحویل`}
      confirmLabel="بسته شود"
      error={error}
      disabled={!reason.trim()}
      firstField={reasonBox}
      onConfirm={closeCase}
      onClose={onClose}
    >
      <Field label="دلیل بستن">
        <TextArea
          ref={reasonBox}
          dir="auto"
          rows={3}
          maxLength={4000}
          value={reason}
          onChange={(e) => explain(e.target.value)}
        />
      </Field>
      <p className="text-sm text-muted">
        رزرو فعال لغو و وسیله آزاد می‌شود. پروندهٔ بسته دوباره باز نمی‌شود. مسافر
        از بسته شدن باخبر می‌شود، ولی دلیل را نمی‌بیند.
      </p>
    </ConfirmDialog>
  );
}
