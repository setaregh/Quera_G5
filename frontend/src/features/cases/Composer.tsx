import { useState } from "react";
import { SendHorizontal } from "lucide-react";
import { Button } from "../../design-system";
import { useDraft } from "./useDraft";

export function Composer({
  scope,
  label,
  placeholder = label,
  action = label,
  small = false,
  autoFocus = false,
  disabled,
  submit,
}: {
  scope: string;
  label: string;
  placeholder?: string;
  action?: string;
  small?: boolean;
  autoFocus?: boolean;
  disabled: boolean;
  submit: (text: string) => Promise<boolean>;
}) {
  const [value, set] = useDraft(scope);
  const [sending, busy] = useState(false);
  const [result, status] = useState("");
  async function send() {
    if (!value.trim() || disabled || sending) return;
    busy(true);
    const ok = await submit(value.trim());
    if (ok) set("");
    status(ok ? "" : "ثبت تأیید نشد");
    busy(false);
  }
  return (
    <form
      className="grid gap-2"
      aria-label={label}
      onSubmit={(event) => {
        event.preventDefault();
        void send();
      }}
    >
      <div
        className={`flex items-end rounded-control border border-field bg-surface focus-within:border-primary/50 focus-within:ring-2 focus-within:ring-primary/15 ${small ? "gap-1 p-1 text-sm" : "flex-wrap gap-2 p-1.5"}`}
      >
        <textarea
          className={`field-sizing-content max-h-40 min-w-0 flex-1 resize-none px-2 py-1 ${small ? "min-h-8" : "min-h-9 basis-48"} placeholder:text-muted placeholder-shown:[direction:rtl] focus:outline-hidden!`}
          autoFocus={autoFocus}
          aria-label={label}
          placeholder={placeholder}
          rows={1}
          maxLength={4000}
          dir="auto"
          value={value}
          disabled={sending}
          onChange={(e) => {
            set(e.target.value);
            status("");
          }}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              void send();
            }
          }}
        />
        <Button
          type="submit"
          size={small ? "compact" : "default"}
          className="ms-auto"
          aria-label={label}
          disabled={disabled || sending || !value.trim()}
        >
          {!small && action}
          <SendHorizontal
            className="-scale-x-100"
            size={16}
            aria-hidden="true"
          />
        </Button>
      </div>
      <small
        className={`text-sm empty:hidden ${result ? "text-error-text" : "text-muted"}`}
        role="status"
      >
        {sending ? "در حال ثبت…" : result}
      </small>
    </form>
  );
}
