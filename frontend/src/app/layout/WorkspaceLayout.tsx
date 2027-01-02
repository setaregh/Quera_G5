import { useEffect, useRef, type ReactNode } from "react";
import { useSession } from "@/features/auth/hooks/useSession";
import { useSaving } from "@/hooks/useSaving";
import { ViewContext } from "@/hooks/useViewFocus";
import { restoreFocus } from "@/lib/focus";
import { AppHeader } from "./AppHeader";

export function WorkspaceLayout({
  menu,
  showSaving = false,
  onSignOut,
  children,
}: {
  menu?: ReactNode;
  showSaving?: boolean;
  onSignOut: () => void;
  children: ReactNode;
}) {
  const { user } = useSession();
  const saving = useSaving();
  const shownView = useRef("");

  useEffect(() => {
    if (!saving) restoreFocus();
  }, [saving]);

  return (
    <>
      <AppHeader name={user.full_name} onSignOut={onSignOut}>
        {menu}
      </AppHeader>
      <main
        className="mx-auto grid w-[min(86rem,calc(100%_-_clamp(2rem,6vw,5rem)))] content-start gap-5 py-6"
        id="main-content"
        tabIndex={-1}
      >
        <p role="status" className={saving && showSaving ? "" : "sr-only"}>
          {saving && "در حال ثبت تغییرات…"}
        </p>
        <fieldset disabled={saving} className="min-w-0">
          <legend className="sr-only">محتوای بخش جاری</legend>
          <ViewContext value={shownView}>{children}</ViewContext>
        </fieldset>
      </main>
    </>
  );
}
