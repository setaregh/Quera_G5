import type { ReactNode } from "react";
import { SessionProvider } from "@/features/auth/components/SessionProvider";
import type { Session, User } from "@/features/auth/types/session";

export const operatorUser: User = {
  id: "a",
  role: "operator",
  full_name: "Sara",
  username: "sara",
};

export const passengerUser: User = {
  id: "p",
  role: "passenger",
  full_name: "Reza",
  username: "reza",
};

export const sessionOf = (user: User): Session => ({
  token: "sample",
  expires: 0,
  user,
});

export function SignedIn({
  user,
  expire = () => {},
  children,
}: {
  user: User;
  expire?: () => void;
  children: ReactNode;
}) {
  return (
    <SessionProvider session={sessionOf(user)} expire={expire}>
      {children}
    </SessionProvider>
  );
}
