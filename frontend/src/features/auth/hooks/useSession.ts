import { createContext, useContext } from "react";
import type { Session } from "@/features/auth/types/session";

export const SessionContext = createContext<Session | undefined>(undefined);

export function useSession() {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession needs a signed-in user");
  return session;
}
