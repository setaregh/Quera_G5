import { useRef } from "react";
import { SendHorizontal, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useMessageForm } from "@/features/cases/hooks/useMessageForm";

export function Composer({
  scope,
  label,
  placeholder = label,
  action = label,
  small = false,
  autoFocus = false,
  disabled,
  submit,
  stop,
}: {
  scope: string;
  label: string;
  placeholder?: string;
  action?: string;
  small?: boolean;
  autoFocus?: boolean;
  disabled: boolean;
  submit: (text: string) => Promise<boolean>;
  stop?: () => void;
}) {
  const box = useRef<HTMLTextAreaElement>(null);
  const { value, sending, result, blocked, send, change, sendOnEnter } =
    useMessageForm({ scope, disabled, submit });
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
          ref={box}
          className={`field-sizing-content max-h-40 min-w-0 flex-1 resize-none px-2 py-1 ${small ? "min-h-8" : "min-h-9 basis-48"} placeholder:text-muted placeholder-shown:[direction:rtl] focus:outline-hidden!`}
          autoFocus={autoFocus}
          aria-label={label}
          placeholder={placeholder}
          rows={1}
          maxLength={4000}
          dir="auto"
          value={value}
          disabled={sending}
          onChange={(e) => change(e.target.value)}
          onKeyDown={sendOnEnter}
        />
        <Button
          key={stop ? "stop" : "send"}
          type={stop ? "button" : "submit"}
          size={small ? "sm" : "default"}
          className={`ms-auto ${small ? "" : "min-w-24"}`}
          aria-label={stop ? "توقف پاسخ" : label}
          disabled={!stop && blocked}
          onClick={
            stop &&
            (() => {
              box.current?.focus();
              stop();
            })
          }
        >
          {!small && (stop ? "توقف" : action)}
          {stop ? (
            <Square className="fill-current" size={12} aria-hidden="true" />
          ) : (
            <SendHorizontal
              className="-scale-x-100"
              size={16}
              aria-hidden="true"
            />
          )}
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
