import { useState, type ReactNode, type RefObject } from "react";
import { X } from "lucide-react";
import { Button } from "./ui/button";
import { Dialog, DialogClose, DialogContent, DialogTitle } from "./ui/dialog";
import { useSaving } from "@/hooks/useSaving";
import { focusHeading } from "@/lib/focus";

const keepOpen = (event: Event) => event.preventDefault();

export function Modal({
  title,
  wide = false,
  firstField,
  children,
  onClose,
}: {
  title: ReactNode;
  wide?: boolean;
  firstField?: RefObject<HTMLElement | null>;
  children: ReactNode;
  onClose: () => void;
}) {
  const saving = useSaving();
  const [opener] = useState(() => document.activeElement);
  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open && !saving) onClose();
      }}
    >
      <DialogContent
        aria-describedby={undefined}
        className={wide ? "w-[min(38rem,92vw)]" : "w-[min(27rem,92vw)]"}
        onInteractOutside={keepOpen}
        onOpenAutoFocus={(event) => {
          if (!firstField?.current) return;
          event.preventDefault();
          firstField.current.focus();
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          if (opener instanceof HTMLElement && opener.isConnected)
            opener.focus();
          else focusHeading();
        }}
      >
        <fieldset disabled={saving} className="grid min-w-0 gap-4">
          <div className="flex items-start justify-between gap-3">
            <DialogTitle>{title}</DialogTitle>
            <DialogClose asChild>
              <Button variant="secondary" size="sm" aria-label="بستن پنجره">
                <X size={18} aria-hidden="true" />
              </Button>
            </DialogClose>
          </div>
          {children}
        </fieldset>
      </DialogContent>
    </Dialog>
  );
}
