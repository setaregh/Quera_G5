import type { Session } from "@/features/auth/types/session";

const SESSION_KEY = "session";

function storage() {
  try {
    return window.sessionStorage;
  } catch {
    return undefined;
  }
}

export function saveSession(session?: Session) {
  if (session) storage()?.setItem(SESSION_KEY, JSON.stringify(session));
  else storage()?.removeItem(SESSION_KEY);
}

export function savedSession(): Session | undefined {
  const saved = storage()?.getItem(SESSION_KEY);
  if (!saved) return undefined;
  try {
    const session: Session = JSON.parse(saved);
    return session.user.role && session.expires > Date.now()
      ? session
      : undefined;
  } catch {
    saveSession();
    return undefined;
  }
}
