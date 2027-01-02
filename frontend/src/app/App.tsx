import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import {
  errorText,
  login,
  logout,
  savedSession,
  saveSession,
  type Session,
} from "../shared/api";
import { go } from "../shared/address";
import { SignIn } from "../features/auth/SignIn";
import { Workspace } from "./layout/Workspace";
import type { Workflow } from "../shared/workflow";
import { passengerWorkflow } from "../features/trips/passenger-api";
import { supportWorkflow } from "../features/operator/support/support-api";

const workflows: Partial<Record<Session["user"]["role"], Workflow>> = {
  operator: supportWorkflow,
  passenger: passengerWorkflow,
};

export function App({ gateway }: { gateway?: Workflow }) {
  const [session, setSession] = useState(savedSession);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const signedIn = Boolean(session);
  const previousSignIn = useRef(signedIn);

  useLayoutEffect(() => {
    if (previousSignIn.current !== signedIn) {
      document.querySelector<HTMLElement>("#main-content h1")?.focus();
      previousSignIn.current = signedIn;
    }
  }, [signedIn]);

  const expire = useCallback(() => {
    setSession(undefined);
    setNotice("نشست پایان یافت. دوباره وارد شوید.");
  }, []);

  useEffect(() => {
    saveSession(session);
    if (session) {
      const timer = setTimeout(expire, session.expires - Date.now());
      return () => clearTimeout(timer);
    }
  }, [session, expire]);

  async function signIn(username: string, password: string) {
    setBusy(true);
    setNotice("");
    try {
      setSession(await login(username, password));
    } catch (error) {
      setNotice(errorText(error));
    } finally {
      setBusy(false);
    }
  }

  async function signOut(token: string) {
    setSession(undefined);
    go("/", { replace: true });
    setNotice("");
    setBusy(true);
    try {
      await logout(token);
    } catch {
      setNotice("خروج محلی انجام شد. لغو نشست روی سرور تأیید نشد.");
    } finally {
      setBusy(false);
    }
  }

  if (!session) {
    return <SignIn busy={busy} notice={notice} onSignIn={signIn} />;
  }

  return (
    <>
      <a
        className="fixed start-2 top-2 z-10 rounded-control bg-surface px-4 py-2 text-ink not-focus:[clip-path:inset(50%)]"
        href="#main-content"
      >
        رفتن به محتوای اصلی
      </a>
      <Workspace
        session={session}
        gateway={gateway ?? workflows[session.user.role]}
        expire={expire}
        onSignOut={() => void signOut(session.token)}
      />
    </>
  );
}
