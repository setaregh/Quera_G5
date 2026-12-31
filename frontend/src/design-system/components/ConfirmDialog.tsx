import { useEffect, useState, type ReactNode, type RefObject } from "react";
import { Button } from "./Button";
import { Dialog } from "./Dialog";
import { InlineAlert } from "./InlineAlert";

export function ConfirmDialog({
  title,
  confirmLabel,
  danger = false,
  disabled,
  firstField,
  error,
  children,
  onConfirm,
  onClose,
}: {
  title: string;
  confirmLabel: string;
  danger?: boolean;
  disabled: boolean;
  firstField: RefObject<HTMLElement | null>;
  error: string;
  children: ReactNode;
  onConfirm: () => Promise<boolean>;
  onClose: () => void;
}) {
  const [failed, fail] = useState(false);
  useEffect(() => {
    firstField.current?.focus();
  }, [firstField]);
  return (
    <Dialog title={title} onClose={onClose}>
      {(close) => (
        <>
          {children}
          {failed && error && <InlineAlert>{error}</InlineAlert>}
          <div className="flex flex-wrap items-center gap-3">
            <Button
              variant={danger ? "danger" : "primary"}
              disabled={disabled}
              onClick={async () => {
                fail(false);
                if (await onConfirm()) close();
                else fail(true);
              }}
            >
              {confirmLabel}
            </Button>
            <Button variant="soft" onClick={close}>
              انصراف
            </Button>
          </div>
        </>
      )}
    </Dialog>
  );
}
