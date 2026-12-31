import { useState } from "react";
import { Button, Field, TextArea } from "../../design-system";
import { useDraft } from "./useDraft";

export function Composer({
  scope,
  label,
  disabled,
  submit,
}: {
  scope: string;
  label: string;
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
    status(ok ? "ثبت شد" : "ثبت تأیید نشد");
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
      <Field label={label}>
        <TextArea
          rows={3}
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
      </Field>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={disabled || sending || !value.trim()}>
          {label}
        </Button>
        <small className="text-muted" role="status">
          {sending ? "در حال ثبت…" : result}
        </small>
      </div>
    </form>
  );
}
