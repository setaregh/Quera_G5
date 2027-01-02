import { useCallback, useEffect, useState } from "react";
import { login, logout } from "@/features/auth/api/auth-api";
import {
  LOGOUT_UNCONFIRMED,
  SESSION_ENDED,
} from "@/features/auth/constants/notices";
import type { Session } from "@/features/auth/types/session";
import {
  savedSession,
  saveSession,
} from "@/features/auth/utils/session-storage";
import { go } from "@/lib/address";
import { WRONG_LOGIN } from "@/lib/http/error-messages";
import { errorText, isUnauthorized } from "@/lib/http/http-error";

type Auth = { session?: Session; notice: string };

export function useAuth() {
  const [{ session, notice }, change] = useState<Auth>(() => ({
    session: savedSession(),
    notice: "",
  }));
  const [busy, setBusy] = useState(false);

  const expire = useCallback((ended: Session) => {
    change((current) =>
      current.session === ended ? { notice: SESSION_ENDED } : current,
    );
  }, []);

  useEffect(() => {
    saveSession(session);
    if (!session) return;
    const timer = setTimeout(
      () => expire(session),
      session.expires - Date.now(),
    );
    return () => clearTimeout(timer);
  }, [session, expire]);

  async function signIn(username: string, password: string) {
    setBusy(true);
    change({ notice: "" });
    try {
      change({ session: await login(username, password), notice: "" });
    } catch (error) {
      change({
        notice: isUnauthorized(error) ? WRONG_LOGIN : errorText(error),
      });
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    if (!session) return;
    change({ notice: "" });
    go("/", { replace: true });
    setBusy(true);
    try {
      await logout(session.token);
    } catch {
      change((current) => ({ ...current, notice: LOGOUT_UNCONFIRMED }));
    } finally {
      setBusy(false);
    }
  }

  return { session, notice, busy, expire, signIn, signOut };
}
