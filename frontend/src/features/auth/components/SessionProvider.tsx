import { useEffect, useState, type ReactNode } from "react";
import { QueryClientProvider } from "@tanstack/react-query";
import { SessionContext } from "@/features/auth/hooks/useSession";
import type { Session } from "@/features/auth/types/session";
import { createQueryClient } from "@/lib/query-client";

export function SessionProvider({
  session,
  expire,
  children,
}: {
  session: Session;
  expire: (session: Session) => void;
  children: ReactNode;
}) {
  const [client] = useState(() => createQueryClient(() => expire(session)));
  useEffect(() => () => client.clear(), [client]);
  return (
    <SessionContext value={session}>
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </SessionContext>
  );
}
