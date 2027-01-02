import { lazy, Suspense, useRef } from "react";
import { PageLoader } from "@/components/PageLoader";
import { SessionProvider } from "@/features/auth/components/SessionProvider";
import { SignIn } from "@/features/auth/components/SignIn";
import { useAuth } from "@/features/auth/hooks/useAuth";
import { focusHeading } from "@/lib/focus";
import { AfterMount } from "./AfterMount";

const workspaces = {
  operator: lazy(() => import("./layout/OperatorWorkspace")),
  passenger: lazy(() => import("./layout/PassengerWorkspace")),
};

export function App() {
  const { session, notice, busy, expire, signIn, signOut } = useAuth();
  const signedIn = Boolean(session);
  const previousSignIn = useRef(signedIn);

  function focusAfterChange() {
    if (previousSignIn.current === signedIn) return;
    previousSignIn.current = signedIn;
    focusHeading();
  }

  if (!session)
    return (
      <>
        <SignIn busy={busy} notice={notice} onSignIn={signIn} />
        <AfterMount run={focusAfterChange} />
      </>
    );

  const Workspace = workspaces[session.user.role];
  return (
    <SessionProvider key={session.token} session={session} expire={expire}>
      <Suspense fallback={<PageLoader />}>
        <a
          className="fixed start-2 top-2 z-10 rounded-control bg-surface px-4 py-2 text-ink not-focus:[clip-path:inset(50%)]"
          href="#main-content"
        >
          رفتن به محتوای اصلی
        </a>
        <Workspace onSignOut={() => void signOut()} />
        <AfterMount run={focusAfterChange} />
      </Suspense>
    </SessionProvider>
  );
}
