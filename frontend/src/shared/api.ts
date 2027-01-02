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
  case_count: number;
};
export class HttpError extends Error {
  constructor(
    public status: number,
    code: string,
    login = false,
  ) {
    const messages: Record<string, string> = {
      vehicle_not_found: "خودرو پیدا نشد. دوباره پلاک را انتخاب کنید.",
      trip_not_found: "این سفر در دسترس نیست.",
      client_report_id_conflict:
        "این شناسه برای گزارش دیگری استفاده شده است. ثبت قبلی را بررسی کنید.",
      item_already_reserved: "این وسیله قبلاً رزرو شده است.",
      reservation_ended: "این رزرو پایان یافته است.",
      item_changed: "وسیله در این فاصله تغییر کرده است. دوباره بررسی کنید.",
      item_merged:
        "این وسیله با گزارش دیگری یکی شده است. صفحهٔ به‌روز آن را ببینید.",
      both_items_reserved:
        "هر دو وسیله رزرو شده‌اند. اول یکی از دو رزرو باید لغو شود.",
      same_item: "این کد از قبل برای همین وسیله ثبت شده است.",
      new_passenger_message:
        "مسافر پیام جدیدی فرستاده است. آن را بخوانید و دوباره رزرو کنید.",
      case_not_open: "این پرونده در حال پیگیری نیست.",
      item_not_found: "این وسیله پیدا نشد.",
      report_not_found: "این گزارش پیدا نشد.",
      reservation_not_found: "این رزرو پیدا نشد.",
      case_closed: "پرونده بسته شده است.",
      case_already_accepted: "کارشناس دیگری این پرونده را قبول کرده است.",
      case_not_waiting: "مسافر هنوز درخواست کارشناس نداده است.",
      not_responsible:
        "این پرونده دست کارشناس دیگری است. پیش‌نویس شما محفوظ است.",
      already_responsible: "این پرونده همین حالا هم با شماست.",
      operator_not_found: "این همکار در دسترس نیست.",
      case_not_assigned: "این پرونده دست شما نیست.",
      case_not_found: "این پرونده پیدا نشد.",
      too_many_answers:
        "پیام‌های زیادی فرستاده‌اید. یک دقیقه صبر کنید. متن شما محفوظ است.",
      waiting_for_operator: "منتظر پذیرش کارشناس هستید.",
      summary_outdated:
        "مسافر پیام جدیدی فرستاده است. یک خلاصهٔ جدید تهیه کنید.",
      summary_not_a_draft: "این خلاصه قبلاً بررسی شده است.",
      too_many_summaries:
        "برای این پرونده چند خلاصه گرفته‌اید. یک دقیقه صبر کنید.",
      nothing_to_summarize: "مسافر هنوز پیامی ننوشته است.",
      operator_responsible: "کارشناس به این پرونده پاسخ می‌دهد.",
      duplicate_request: "این درخواست قبلاً ثبت شده است.",
      not_connected: "این بخش هنوز به سرور متصل نیست.",
    };
    super(
      messages[code] ??
        (
          {
            401: login
              ? "نام کاربری یا رمز عبور درست نیست."
              : "نشست پایان یافت. دوباره وارد شوید.",
            403: "اجازهٔ انجام این کار را ندارید.",
            404: "موردی که می‌خواستید پیدا نشد.",
            409: "اطلاعات تغییر کرده است. وضعیت جدید را بررسی کنید.",
            422: "اطلاعات واردشده را بررسی کنید.",
            429: "تعداد تلاش‌ها زیاد است. کمی بعد دوباره تلاش کنید.",
            503: "سرور الان شلوغ است. کمی بعد دوباره تلاش کنید.",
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
  method?: "POST",
): Promise<T> {
  return (await send(path, token, body, method)).json();
}
export async function requestPage<T>(path: string, token: string) {
  const response = await send(path, token);
  return {
    rows: (await response.json()) as T[],
    total: Number(response.headers.get("X-Total-Count")),
  };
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
export const isNotFound = (e: unknown) =>
  e instanceof HttpError && (e.status === 404 || e.status === 422);
export const errorText = (e: unknown) =>
  e instanceof HttpError ? e.message : "ارتباط قطع شد. دوباره تلاش کنید.";
