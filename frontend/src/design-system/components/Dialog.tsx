import { useEffect, useId, useRef, type ReactNode } from "react";
import { X } from "lucide-react";
import { Button } from "./Button";

export function Dialog({
  title,
  wide = false,
  children,
  onClose,
}: {
  title: ReactNode;
  wide?: boolean;
  children: (close: () => void) => ReactNode;
  onClose: () => void;
}) {
  const titleId = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  const close = () => dialog.current?.close();
  useEffect(() => {
    if (!dialog.current?.open) dialog.current?.showModal();
  }, []);
  return (
    <dialog
      ref={dialog}
      aria-labelledby={titleId}
      onClose={onClose}
      className={`m-auto rounded-panel bg-surface p-6 text-ink backdrop:bg-black/50 ${wide ? "w-[min(38rem,92vw)]" : "w-[min(27rem,92vw)]"}`}
    >
      <div className="grid gap-4">
        <div className="flex items-start justify-between gap-3">
          <h2 className="text-lg font-bold" id={titleId}>
            {title}
          </h2>
          <Button
            variant="quiet"
            size="compact"
            aria-label="بستن پنجره"
            onClick={close}
          >
            <X size={18} aria-hidden="true" />
          </Button>
        </div>
        {children(close)}
      </div>
    </dialog>
  );
}
