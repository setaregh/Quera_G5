import type { ReactNode } from "react";
import { CircleUserRound, LogOut } from "lucide-react";
import { Brand } from "../../shared/components/Brand";
import { Button } from "../../design-system";

export function AppHeader({
  name,
  onSignOut,
  operator = false,
  children,
}: {
  name: string;
  onSignOut: () => void;
  operator?: boolean;
  children?: ReactNode;
}) {
  return (
    <header className="border-b border-line bg-surface py-3 queue:grid queue:h-16 queue:items-center queue:py-0">
      <div
        className={`mx-auto flex flex-wrap items-center gap-x-6 gap-y-3 ${operator ? "w-[min(86rem,calc(100%_-_clamp(2rem,6vw,5rem)))]" : "w-[min(1100px,92%)]"}`}
      >
        <Brand className="text-primary" />
        {children}
        <div className="ms-auto flex items-center gap-3">
          <span className="flex items-center gap-2">
            <CircleUserRound
              className="text-primary"
              size={22}
              aria-hidden="true"
            />
            <bdi>{name}</bdi>
          </span>
          <Button variant="soft" onClick={onSignOut}>
            <LogOut size={16} aria-hidden="true" />
            خروج
          </Button>
        </div>
      </div>
    </header>
  );
}
