import { Component, type ReactNode } from "react";
import { TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/EmptyState";

export class ErrorBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <main className="grid min-h-dvh place-items-center" role="alert">
        <EmptyState Icon={TriangleAlert} title="نمایش صفحه ممکن نشد.">
          <p>صفحه را دوباره باز کنید. پیام‌های ثبت‌شده حفظ شده‌اند.</p>
          <Button onClick={() => location.reload()}>بارگذاری دوباره</Button>
        </EmptyState>
      </main>
    );
  }
}
