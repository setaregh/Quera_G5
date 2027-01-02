import { useState, type ReactNode, type RefObject } from "react";
import { Alert } from "./ui/alert";
import { Button } from "./ui/button";
import { Spinner } from "./ui/spinner";
import { Modal } from "./Modal";

export function ConfirmDialog({
  title,
  confirmLabel,
  destructive = false,
  disabled = false,
  firstField,
  error,
  children,
  onConfirm,
  onClose,
}: {
  title: string;
  confirmLabel: string;
  destructive?: boolean;
  disabled?: boolean;
  firstField?: RefObject<HTMLElement | null>;
  error: string;
  children: ReactNode;
  onConfirm: () => Promise<boolean>;
  onClose: () => void;
}) {
  const [failed, fail] = useState(false);
  const [saving, save] = useState(false);

  async function confirm() {
    fail(false);
    save(true);
    const saved = await onConfirm();
    save(false);
    if (saved) onClose();
    else fail(true);
  }

  return (
    <Modal title={title} firstField={firstField} onClose={onClose}>
      {children}
      {failed && error && <Alert>{error}</Alert>}
      <div className="flex flex-wrap items-center gap-3">
        <Button
          variant={destructive ? "destructive" : "default"}
          disabled={disabled}
          onClick={() => void confirm()}
        >
          {saving && <Spinner className="text-current" />}
          {confirmLabel}
        </Button>
        <Button variant="soft" onClick={onClose}>
          انصراف
        </Button>
      </div>
    </Modal>
  );
}
