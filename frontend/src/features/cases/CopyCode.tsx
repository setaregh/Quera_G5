import { useEffect, useState } from "react";
import { Check, Copy } from "lucide-react";
import { Button } from "../../design-system";

const SHOW_RESULT_FOR = 2500;

export function CopyCode({ code }: { code: string }) {
  const [result, setResult] = useState<"copied" | "failed">();
  useEffect(() => {
    if (!result) return;
    const timer = setTimeout(() => setResult(undefined), SHOW_RESULT_FOR);
    return () => clearTimeout(timer);
  }, [result]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(code);
      setResult("copied");
    } catch {
      setResult("failed");
    }
  }

  const Icon = result === "copied" ? Check : Copy;
  return (
    <span className="inline-flex items-center gap-2">
      <Button
        variant="quiet"
        size="icon"
        aria-label="کپی کد پیگیری"
        title="کپی کد پیگیری"
        onClick={() => void copy()}
      >
        <Icon size={14} aria-hidden="true" />
      </Button>
      <span
        role="status"
        className={`text-xs ${result === "failed" ? "text-error-text" : "text-success-text"}`}
      >
        {result === "copied" && "کپی شد"}
        {result === "failed" && "کپی نشد"}
      </span>
    </span>
  );
}
