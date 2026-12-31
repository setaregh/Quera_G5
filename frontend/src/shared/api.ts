export type User = {
  id: string;
  full_name: string;
  username: string;
  role: "operator" | "passenger";
};
export type Trip = {
  id: string;
  origin: string;
  destination: string;
  started_at: string;
  ended_at: string;
};
export class HttpError extends Error {
  constructor(
    public status: number,
    code: string,
    login = false,
  ) {
    const messages: Record<string, string> = {
      item_already_reserved: "این وسیله قبلاً رزرو شده است.",
      reservation_ended: "این رزرو پایان یافته است.",
      item_changed: "مشخصات وسیله تغییر کرده است.",
      case_closed: "پرونده بسته شده است.",
    };
    super(
      messages[code] ??
        (
          {
            401: login
              ? "نام کاربری یا رمز عبور درست نیست."
              : "نشست پایان یافت. دوباره وارد شوید.",
            403: "اجازهٔ انجام این کار را ندارید.",
            409: "اطلاعات تغییر کرده است. وضعیت جدید را بررسی کنید.",
            422: "اطلاعات واردشده را بررسی کنید.",
            429: "تعداد تلاش‌ها زیاد است. کمی بعد دوباره تلاش کنید.",
          } as Record<number, string>
        )[status] ??
        "ارتباط با سرور برقرار نشد.",
    );
  }
}
async function send(
  path: string,
  token?: string,
  body?: object,
  method = body ? "POST" : "GET",
): Promise<Response> {
  const response = await fetch("/api/v1/" + path, {
    method,
    signal: AbortSignal.timeout(12000),
    cache: "no-store",
    headers: {
      ...(token && { Authorization: "Bearer " + token }),
      ...(body && { "Content-Type": "application/json" }),
    },
    body: JSON.stringify(body),
  });
  if (!response.ok)
    throw new HttpError(
      response.status,
      (await response.json().catch(() => null))?.error?.code,
      path === "auth/login",
    );
  return response;
}
export async function request<T>(
  path: string,
  token?: string,
  body?: object,
): Promise<T> {
  return (await send(path, token, body)).json();
}
export const logout = (token: string) =>
  send("auth/logout", token, undefined, "POST");
export async function login(username: string, password: string) {
  const { access_token: token, expires_in } = await request<{
    access_token: string;
    expires_in: number;
  }>("auth/login", undefined, { username, password });
  const user = await request<User>("auth/me", token);
  if (!["operator", "passenger"].includes(user.role))
    throw new HttpError(403, "");
  return { user, token, expires: Date.now() + expires_in * 1000 };
}
export type Session = Awaited<ReturnType<typeof login>>;
export const errorText = (e: unknown) =>
  e instanceof HttpError ? e.message : "ارتباط قطع شد. دوباره تلاش کنید.";
