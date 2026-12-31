import { useState } from "react";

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
