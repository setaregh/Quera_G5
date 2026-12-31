import { LogOut } from "lucide-react";
import { Brand } from "../../shared/components/Brand";
import { Button } from "../../design-system";

export function AppHeader({
  name,
  onSignOut,
  operator = false,
}: {
  name: string;
  onSignOut: () => void;
  operator?: boolean;
}) {
  return (
    <header className="border-b border-line bg-surface py-4">
      <div
        className={`mx-auto flex flex-wrap items-center justify-between gap-3 ${operator ? "w-[min(86rem,calc(100%_-_clamp(2rem,6vw,5rem)))]" : "w-[min(1100px,92%)]"}`}
      >
        <Brand className="text-primary" />
        <div className="flex flex-wrap items-center gap-3">
          <bdi>{name}</bdi>
          <Button variant="soft" onClick={onSignOut}>
            <LogOut size={16} aria-hidden="true" />
            خروج
          </Button>
        </div>
      </div>
    </header>
  );
}
