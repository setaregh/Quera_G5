import { useState } from "react";
import { types, type Action } from "./workflow";
export type Run = (action: Action) => Promise<boolean>;
export function Options({
  values = types,
}: {
  values?: Record<string, string>;
}) {
  return Object.entries(values).map(([value, label]) => (
    <option key={value} value={value}>
      {label}
    </option>
  ));
}
const drafts = new Map<string, string>();
export function useDraft(key: string) {
  const [, render] = useState(0);
  return [
    drafts.get(key) ?? "",
    (value: string) => {
      if (value) drafts.set(key, value);
      else drafts.delete(key);
      render((n) => n + 1);
    },
  ] as const;
}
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
    <div className="grid gap-2">
      <label>
        {label}
        <textarea
          rows={3}
          maxLength={4000}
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
      </label>
      <div className="row">
        <button disabled={disabled || sending || !value.trim()} onClick={send}>
          {sending ? "در حال ثبت…" : label}
        </button>
        <small role="status">{result}</small>
      </div>
    </div>
  );
}
