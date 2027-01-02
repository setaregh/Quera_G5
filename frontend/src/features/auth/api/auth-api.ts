import type { Session, User } from "@/features/auth/types/session";
import { get, post } from "@/lib/http/client";
import { HttpError } from "@/lib/http/http-error";

type LoginAnswer = { access_token: string; expires_in: number };

export async function login(
  username: string,
  password: string,
): Promise<Session> {
  const { access_token: token, expires_in } = await post<LoginAnswer>(
    "auth/login",
    undefined,
    { username, password },
  );
  const user = await get<User>("auth/me", token);
  if (!["operator", "passenger"].includes(user.role)) throw new HttpError(403);
  return { user, token, expires: Date.now() + expires_in * 1000 };
}

export const logout = (token: string) => post("auth/logout", token);
