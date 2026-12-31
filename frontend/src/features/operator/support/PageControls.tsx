import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "../../../design-system";

export function PageControls({
  page,
  more,
  change,
}: {
  page: number;
  more: boolean;
  change: (page: number) => void;
}) {
  return (
    <nav
      className="flex items-center justify-between gap-2 border-t border-line px-5 py-3"
      aria-label="صفحه‌های فهرست"
    >
      <Button
        variant="quiet"
        size="compact"
        disabled={page === 1}
        onClick={() => change(page - 1)}
      >
        <ChevronRight size={16} aria-hidden="true" />
        قبلی
      </Button>
      <span className="text-sm text-muted">
        صفحهٔ {page.toLocaleString("fa-IR")}
      </span>
      <Button
        variant="quiet"
        size="compact"
        disabled={!more}
        onClick={() => change(page + 1)}
      >
        بعدی
        <ChevronLeft size={16} aria-hidden="true" />
      </Button>
    </nav>
  );
}
