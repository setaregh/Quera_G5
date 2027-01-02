import { useState, type KeyboardEvent } from "react";
import { useDraft } from "./useDraft";

export function useMessageForm({
  scope,
  disabled = false,
  submit,
}: {
  scope: string;
  disabled?: boolean;
  submit: (text: string) => Promise<boolean>;
}) {
  const [value, setValue] = useDraft(scope);
  const [sending, setSending] = useState(false);
  const [result, setResult] = useState("");
  const blocked = disabled || sending || !value.trim();

  async function send() {
    if (blocked) return;
    setSending(true);
    const ok = await submit(value.trim());
    if (ok) setValue("");
    setResult(ok ? "" : "ثبت تأیید نشد");
    setSending(false);
  }

  return {
    value,
    sending,
    result,
    blocked,
    send,
    change(text: string) {
      setValue(text);
      setResult("");
    },
    sendOnEnter(event: KeyboardEvent) {
      if (
        event.key === "Enter" &&
        !event.shiftKey &&
        !event.nativeEvent.isComposing
      ) {
        event.preventDefault();
        void send();
      }
    },
  };
}
