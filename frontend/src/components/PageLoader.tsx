import { Brand } from "./Brand";
import { Spinner } from "./ui/spinner";

export function PageLoader() {
  return (
    <div
      role="status"
      className="grid min-h-dvh place-content-center justify-items-center gap-4"
    >
      <Brand />
      <Spinner size={24} label="در حال باز کردن پنل" />
    </div>
  );
}
