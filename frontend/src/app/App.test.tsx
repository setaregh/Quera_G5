// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  render,
  screen,
  fireEvent,
  cleanup,
  waitFor,
  within,
} from "@testing-library/react";
import { App } from "./App";
import { ErrorBoundary } from "./ErrorBoundary";
it("stops or retries the reply without sending the passenger message again", () => {
  const run = vi.fn();
  const message = { ...ticket.messages[0], sender: "assistant" as const };
  const view = (status: "streaming" | "interrupted") => (
    <Chat
      user={passenger}
      run={run}
      ticket={{
        ...ticket,
        status: "assistant",
        owner: undefined,
        messages: [{ ...message, status }],
      }}
    />
  );
  const { rerender } = render(view("streaming"));
  const box = screen.getByRole("textbox", { name: "ارسال پیام" });
  expect(screen.queryByRole("button", { name: "ارسال پیام" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "توقف پاسخ" }));
  expect(document.activeElement).toBe(box);
  rerender(view("interrupted"));
  expect(screen.queryByRole("button", { name: "توقف پاسخ" })).toBeNull();
  expect(screen.getByRole("button", { name: "ارسال پیام" })).toBeTruthy();
  const answer = within(screen.getByRole("log"));
  expect(answer.getByText("پاسخ ناقص ماند")).toBeTruthy();
  fireEvent.click(answer.getByRole("button", { name: "تلاش دوباره" }));
  fireEvent.click(screen.getByText("درخواست کارشناس"));
  expect(run.mock.calls.map(([a]) => a.type)).toEqual([
    "stop",
    "retry",
    "escalate",
  ]);
  expect(run.mock.calls[1][0].message).toBe("m");
});
it("keeps an edited summary when an old model result arrives", async () => {
  const draft = {
    id: "d",
    text: { details: "old", points: "", question: "" },
    status: "draft" as const,
    stale: false,
  };
  let summary: StaffCase["summary"] = draft;
  const read = readFrom(() => ({
    ...data,
    cases: [{ ...ticket, summary }],
  }));
  auth(operator);
  render(<App gateway={{ read, execute: vi.fn() }} />);
  signIn();
  fireEvent.click(await screen.findByText("پرونده‌های من"));
  fireEvent.click(await screen.findByText(/C-14/));
  fireEvent.click(screen.getByRole("button", { name: "خلاصهٔ گفتگو" }));
  fireEvent.change(screen.getByLabelText("مشخصات وسیله"), {
    target: { value: "edited" },
  });
  summary = {
    ...draft,
    text: { ...draft.text, details: "late" },
    stale: true,
  };
  await screen.findByText(/پیام جدیدی فرستاده/, {}, { timeout: 3000 });
  expect(screen.getByDisplayValue("edited")).toBeTruthy();
  expect((screen.getByText("تأیید") as HTMLButtonElement).disabled).toBe(true);
});
import { Chat } from "../features/cases/Chat";
import { dayOf } from "../features/operator/inventory/found-time";
import { Composer } from "../features/cases/Composer";
import {
  latest,
  type Snapshot,
  type StaffCase,
  type Workflow,
} from "../shared/workflow";
import { fakeCasePage } from "../features/operator/support/fakeCasePage";
import { fakeChatServer } from "../features/trips/fakeChatServer";
import { HttpError, type User } from "../shared/api";
const operator: User = {
  id: "a",
  role: "operator",
  full_name: "Sara",
  username: "sara",
};
const passenger: User = { ...operator, id: "p", role: "passenger" };
const at = "2026-12-01T16:00:00Z";
const ticket: StaffCase = {
  id: "c",
  trip: "t",
  version: 1,
  kind: "bag",
  code: "C-14",
  passenger: "Niloofar",
  vehicle: { name: "car", plate: "12", driver: "Ali" },
  ended: at,
  owner: { id: "a", name: "Sara" },
  status: "in_progress",
  notes: [{ author: "Sara", text: "private", at }],
  history: [],
  held: [],
  messages: [
    {
      id: "m",
      sender: "passenger",
      content: "**hello** <img src=x onerror=alert(1)>",
      status: "complete",
      at,
    },
  ],
};
const data: Extract<Snapshot, { role: "operator" }> = {
  role: "operator",
  revision: 1,
  cases: [ticket],
  staff: [],
};
let revision = 0;
const readFrom =
  (current: () => typeof data): Workflow["read"] =>
  async (_, view) => {
    const next = current();
    return {
      ...next,
      revision: ++revision,
      list: fakeCasePage(next.cases, view, operator.id),
    };
  };
beforeEach(() => {
  window.history.replaceState(null, "", "/");
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
});
afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});
function auth(user: User) {
  const fetch = vi.fn(async (path: string) =>
    path.includes("/cases?")
      ? Response.json([])
      : path.endsWith("logout")
        ? new Response(null, { status: 204 })
        : Response.json(
            path.endsWith("login")
              ? { access_token: "sample", expires_in: 1800 }
              : path.endsWith("me")
                ? user
                : [
                    {
                      id: "t",
                      origin: "A",
                      destination: "B",
                      started_at: at,
                      ended_at: at,
                      case_count: 0,
                    },
                  ],
          ),
  );
  vi.stubGlobal("fetch", fetch);
  return fetch;
}
function signIn() {
  fireEvent.change(screen.getByLabelText("نام کاربری"), {
    target: { value: "sara" },
  });
  fireEvent.change(screen.getByLabelText("رمز عبور"), {
    target: { value: "pass" },
  });
  fireEvent.click(screen.getByText("ورود"));
}

it("names the main views and moves focus when the signed-in view changes", async () => {
  auth(operator);
  const gateway: Workflow = {
    read: readFrom(() => data),
    execute: vi.fn(),
  };
  render(<App gateway={gateway} />);
  expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  expect(screen.getByRole("form", { name: "ورود به حساب" })).toBeTruthy();

  signIn();
  const supportHeading = await screen.findByRole("heading", {
    level: 1,
    name: "پنل پشتیبانی",
  });
  expect(document.activeElement).toBe(supportHeading);
  expect(
    within(screen.getByRole("banner")).getByRole("button", {
      name: "پرونده‌ها",
      current: "page",
    }),
  ).toBeTruthy();
  expect(
    screen
      .getByRole("link", { name: "رفتن به محتوای اصلی" })
      .getAttribute("href"),
  ).toBe(`#${screen.getByRole("main").id}`);
  expect(
    screen
      .getByRole("searchbox", { name: "جست‌وجوی پرونده" })
      .closest("search")
      ?.getAttribute("aria-label"),
  ).toBe("جست‌وجو در پرونده‌ها");

  fireEvent.click(screen.getByRole("button", { name: "پرونده‌های من" }));
  const caseRow = await screen.findByRole("button", { name: /C-14/ });
  fireEvent.click(caseRow);
  expect(document.activeElement).toBe(
    screen.getByRole("heading", { level: 2, name: /C-14/ }),
  );
  const log = screen.getByRole("log", { name: "پیام‌های گفتگو" });
  expect(log.tabIndex).toBe(0);
  log.focus();
  expect(document.activeElement).toBe(log);
  expect(log.querySelector("ol > li time")?.getAttribute("datetime")).toBe(at);

  fireEvent.click(screen.getByRole("button", { name: "بازگشت به صف" }));
  await waitFor(() => expect(document.activeElement).toBe(caseRow));
  expect(
    screen.getByRole("button", { name: "پرونده‌های من", pressed: true }),
  ).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "وسایل پیداشده" }));
  expect(document.activeElement).toBe(
    screen.getByRole("heading", { level: 1, name: "وسایل پیداشده" }),
  );
});

it("searches the chosen list first, then the other cases, and preserves filters when returning to the queue", async () => {
  auth(operator);
  const gateway: Workflow = {
    read: readFrom(() => data),
    execute: vi.fn(),
  };
  render(<App gateway={gateway} />);
  signIn();
  const search = await screen.findByRole("searchbox", {
    name: "جست‌وجوی پرونده",
  });
  fireEvent.change(search, { target: { value: "c-14" } });
  expect(
    await screen.findByRole("list", { name: "بقیهٔ پرونده‌ها" }),
  ).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "پرونده‌های من" }));
  expect((search as HTMLInputElement).value).toBe("c-14");
  expect(await screen.findByRole("list", { name: "پرونده‌ها" })).toBeTruthy();
  expect(screen.queryByRole("list", { name: "بقیهٔ پرونده‌ها" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "منتظر کارشناس" }));
  expect(
    screen.getByRole("button", { name: "منتظر کارشناس", pressed: true }),
  ).toBeTruthy();
  const row = await screen.findByRole("button", {
    name: /C-14.*در حال پیگیری.*Sara/,
  });
  fireEvent.click(row);
  fireEvent.click(screen.getByRole("button", { name: "بازگشت به صف" }));
  await waitFor(() => expect(document.activeElement).toBe(row));
  expect((search as HTMLInputElement).value).toBe("c-14");

  fireEvent.change(search, { target: { value: "unknown" } });
  expect(await screen.findByText("پرونده‌ای پیدا نشد.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "پاک کردن جست‌وجو" }));
  expect((search as HTMLInputElement).value).toBe("");
  expect(document.activeElement).toBe(search);
  expect(
    screen.getByRole("button", { name: "منتظر کارشناس", pressed: true }),
  ).toBeTruthy();
});

it("exposes the passenger report form as a named disclosure", async () => {
  auth(passenger);
  render(<App />);
  signIn();
  const toggle = await screen.findByRole("button", {
    name: /A.*B/,
    expanded: false,
  });
  const panel = document.getElementById(toggle.getAttribute("aria-controls")!);
  expect(panel?.hidden).toBe(true);
  fireEvent.click(toggle);
  expect(screen.getByRole("button", { name: /A.*B/, expanded: true })).toBe(
    toggle,
  );
  expect(panel?.hidden).toBe(false);
  expect(
    screen.getByRole("form", { name: "ثبت گزارش و شروع گفتگو" }),
  ).toBeTruthy();
  fireEvent.click(toggle);
  await waitFor(() => expect(panel?.hidden).toBe(true));
});

it("reports a lost item, chats and asks for an operator", async () => {
  const answer = auth(passenger);
  const server = fakeChatServer();
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    const found = server.answer(path, init);
    if (found) return found;
    if (!path.endsWith("/trips")) return answer(path);
    const [trip] = await (await answer(path)).json();
    return Response.json([{ ...trip, case_count: server.countOf(trip.id) }]);
  });
  render(<App />);
  signIn();
  fireEvent.click(await screen.findByRole("button", { name: /A.*B/ }));
  const form = screen.getByRole("form", { name: "ثبت گزارش و شروع گفتگو" });
  fireEvent.change(within(form).getByRole("textbox"), {
    target: { value: "کیف آبی" },
  });
  fireEvent.submit(form);
  const heading = await screen.findByRole("heading", { name: /C-101/ });
  await waitFor(() => expect(document.activeElement).toBe(heading));
  expect(screen.queryByRole("form", { name: /ثبت گزارش/ })).toBeNull();
  expect(window.location.pathname).toBe("/cases/case-1");
  const opened = within(screen.getByRole("article", { name: /C-101/ }));
  await opened.findByText("Which color?");

  const box = screen.getByRole("textbox", { name: "ارسال پیام" });
  fireEvent.change(box, { target: { value: "رنگ آن آبی است" } });
  fireEvent.keyDown(box, { key: "Enter" });
  await opened.findByText("رنگ آن آبی است");
  expect((box as HTMLTextAreaElement).value).toBe("");

  fireEvent.click(screen.getByText("درخواست کارشناس"));
  await opened.findByText("منتظر کارشناس");
  server.change("case-1", {
    status: "in_progress",
    assigned_operator: { full_name: "Sara" },
  });
  await opened.findByText("Sara", {}, { timeout: 2000 });
  fireEvent.click(screen.getByRole("button", { name: "بازگشت به فهرست" }));
  await waitFor(() =>
    expect(document.activeElement).toBe(
      screen.getByRole("button", { name: /C-101/ }),
    ),
  );

  cleanup();
  render(<App />);
  expect(await screen.findByRole("button", { name: /C-101/ })).toBeTruthy();
});

it("registers the selected vehicle, clears edited selections and replays a lost receipt", async () => {
  const car = {
    id: "vehicle-id",
    plate: "۱۲ب۳۴۵",
    model: "پژو",
    color: "سفید",
  };
  const reports: Record<string, string>[] = [];
  const fetch = vi.fn(async (path: string, init: RequestInit) => {
    if (path.endsWith("/login"))
      return Response.json({ access_token: "demo", expires_in: 1800 });
    if (path.endsWith("/me")) return Response.json(operator);
    if (path.includes("/vehicles?"))
      return Response.json({
        vehicles: [car],
      });
    if (path.endsWith("/driver-reports")) {
      reports.push(JSON.parse(String(init.body)));
      if (reports.length === 1) throw new TypeError();
      return Response.json(
        { tracking_code: "F-101", original_item_id: "item-id" },
        { status: 201 },
      );
    }
    if (path.endsWith("/items/item-id"))
      return Response.json({
        id: "item-id",
        version: 1,
        status: "free",
        reservation: null,
        past_reservations: [],
        matches: [],
        reports: [
          {
            id: "report-id",
            tracking_code: "F-101",
            vehicle: { ...car, driver_name: "Ali" },
            item_type: "earbuds",
            description: "کیف",
            found_place: "صندلی",
            found_at: at,
            created_by: { id: "a", full_name: "Sara" },
            private_mark: "برچسب",
          },
        ],
      });
    return Response.json([]);
  });
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  signIn();
  fireEvent.click(await screen.findByText("وسایل پیداشده"));
  fireEvent.click(screen.getByText("ثبت وسیله"));
  const box = screen.getByRole("combobox", { name: "ماشین و پلاک" });
  const change = (value: string) =>
    fireEvent.change(box, { target: { value } });
  const save = screen.getByRole("button", {
    name: "ذخیرهٔ گزارش",
  }) as HTMLButtonElement;
  change("۱۲-");
  await new Promise((resolve) => setTimeout(resolve, 350));
  expect(fetch.mock.calls.some(([path]) => path.includes("/vehicles?"))).toBe(
    false,
  );
  const day = dayOf(new Date(Date.now() - 24 * 60 * 60 * 1000));
  for (const [label, value] of [
    ["محل پیدا شدن", "صندلی"],
    ["توضیحات راننده", "کیف"],
    ["نشانهٔ خصوصی (اختیاری)", "برچسب"],
    ["روز پیدا شدن", day],
    ["ساعت پیدا شدن", "11:30"],
  ]) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
  expect(save.disabled).toBe(true);
  change("12ب");
  fireEvent.click(await screen.findByRole("option", { name: /پژو/ }));
  expect(save.disabled).toBe(false);
  expect(screen.getByText("پژو سفید انتخاب شد")).toBeTruthy();
  change("۱۲ب");
  expect(save.disabled).toBe(true);
  await screen.findByRole("option", { name: /پژو/ });
  fireEvent.keyDown(box, { key: "ArrowDown" });
  fireEvent.keyDown(box, { key: "Enter" });
  fireEvent.click(save);
  await waitFor(() => {
    expect(reports.length).toBe(1);
    expect(save.matches(":disabled")).toBe(false);
  });
  fireEvent.click(save);
  expect(await screen.findByText(/گزارش راننده ثبت شد/)).toBeTruthy();
  expect(screen.getByRole("heading", { level: 2, name: /F-101/ })).toBeTruthy();
  expect(reports[0]).toEqual({
    vehicle_id: "vehicle-id",
    client_report_id: expect.any(String),
    item_type: "earbuds",
    description: "کیف",
    found_at: `${day}T08:00:00.000Z`,
    found_place: "صندلی",
    private_mark: "برچسب",
  });
  expect(reports[1]).toEqual(reports[0]);
});

it("uses bearer for passenger trips and logout, forgets the token on logout", async () => {
  const fetch = auth(passenger);
  render(<App />);
  signIn();
  await screen.findByRole("button", { name: /A.*B/ });
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/trips",
    expect.objectContaining({ headers: { Authorization: "Bearer sample" } }),
  );
  expect(localStorage.length).toBe(0);
  fireEvent.click(screen.getByText("خروج"));
  expect(sessionStorage.length).toBe(0);
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/auth/logout",
    expect.objectContaining({
      method: "POST",
      headers: { Authorization: "Bearer sample" },
    }),
  );
});
it("stays signed in after a reload until the token expires", async () => {
  auth(passenger);
  render(<App />);
  signIn();
  await screen.findByRole("button", { name: /A.*B/ });

  cleanup();
  render(<App />);
  expect(await screen.findByRole("button", { name: /A.*B/ })).toBeTruthy();

  cleanup();
  vi.spyOn(Date, "now").mockReturnValue(Date.now() + 1800 * 1000);
  render(<App />);
  expect(screen.getByRole("form", { name: "ورود به حساب" })).toBeTruthy();
  expect(sessionStorage.length).toBe(0);
  vi.restoreAllMocks();
});
it("shows invalid login without granting access", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json({ error: {} }, { status: 401 }),
  );
  render(<App />);
  signIn();
  expect((await screen.findByRole("alert")).textContent).toContain("درست نیست");
});

it("keeps the original pending login state and credential handling", async () => {
  let completeLogin!: (response: Response) => void;
  const pendingLogin = new Promise<Response>((resolve) => {
    completeLogin = resolve;
  });
  const fetch = vi.fn(async (path: string) =>
    path.endsWith("/login") ? pendingLogin : Response.json(operator),
  );
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  fireEvent.change(screen.getByLabelText("نام کاربری"), {
    target: { value: "  sara  " },
  });
  fireEvent.change(screen.getByLabelText("رمز عبور"), {
    target: { value: "  pass  " },
  });
  fireEvent.click(screen.getByRole("button", { name: "ورود" }));

  const submit = screen.getByRole<HTMLButtonElement>("button", {
    name: "در حال ورود…",
  });
  expect(submit.disabled).toBe(true);
  fireEvent.click(submit);
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/auth/login",
    expect.objectContaining({
      method: "POST",
      body: JSON.stringify({ username: "sara", password: "  pass  " }),
    }),
  );

  completeLogin(Response.json({ access_token: "sample", expires_in: 1800 }));
  await screen.findByRole("heading", { name: "پنل پشتیبانی" });
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/auth/me",
    expect.objectContaining({
      method: "GET",
      headers: { Authorization: "Bearer sample" },
    }),
  );
});
it("keeps the newest owner after late responses and disables the old operator", () => {
  const next = {
    ...data,
    revision: 2,
    cases: [{ ...ticket, owner: { id: "b", name: "Amir" } }],
  };
  const { rerender } = render(
    <Chat ticket={ticket} user={operator} run={vi.fn()} />,
  );
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "draft" } });
  rerender(
    <Chat ticket={latest(next, data).cases[0]} user={operator} run={vi.fn()} />,
  );
  expect(screen.getByDisplayValue("draft")).toBeTruthy();
  expect(screen.getByText(/Amir/)).toBeTruthy();
  expect((screen.getByRole("button") as HTMLButtonElement).disabled).toBe(true);
});
it("does not render private fields or execute message HTML", () => {
  const { container } = render(
    <Chat ticket={ticket} user={passenger} run={vi.fn()} />,
  );
  expect(container.querySelector("img")).toBeNull();
  expect(screen.queryByText("private")).toBeNull();
  expect(screen.getByText("hello").tagName).toBe("STRONG");
});
it("separates drafts and ignores shift-enter and whitespace", async () => {
  const submit = vi.fn(async () => true);
  const view = (scope: string) => (
    <Composer scope={scope} label="send" disabled={false} submit={submit} />
  );
  const { rerender } = render(view("first"));
  const box = screen.getByRole("textbox");
  fireEvent.change(box, { target: { value: "  " } });
  fireEvent.keyDown(box, { key: "Enter" });
  fireEvent.change(box, { target: { value: "hello" } });
  fireEvent.keyDown(box, { key: "Enter", shiftKey: true });
  rerender(view("second"));
  expect((box as HTMLTextAreaElement).value).toBe("");
  rerender(view("first"));
  fireEvent.keyDown(box, { key: "Enter" });
  await waitFor(() => expect((box as HTMLTextAreaElement).value).toBe(""));
  expect(submit).toHaveBeenCalledTimes(1);
});
it("reuses the action ID on uncertain acknowledgement, then rotates it", async () => {
  const fetch = auth(operator);
  const execute = vi
    .fn<Workflow["execute"]>()
    .mockRejectedValueOnce(new TypeError())
    .mockResolvedValue({});
  render(<App gateway={{ read: readFrom(() => data), execute }} />);
  signIn();
  fireEvent.click(await screen.findByText("پرونده‌های من"));
  fireEvent.click(await screen.findByText(/C-14/));
  const box = screen.getByRole("textbox", { name: "ارسال پاسخ به مسافر" });
  const send = () => fireEvent.keyDown(box, { key: "Enter" });
  fireEvent.change(box, { target: { value: "hi" } });
  send();
  await screen.findByText("ثبت تأیید نشد");
  send();
  await waitFor(() => expect((box as HTMLTextAreaElement).value).toBe(""));
  expect(screen.queryByText("ثبت تأیید نشد")).toBeNull();
  fireEvent.change(box, { target: { value: "hi" } });
  send();
  await waitFor(() => expect(execute).toHaveBeenCalledTimes(3));
  const ids = execute.mock.calls.map((x) => x[2]);
  expect(ids[1]).toBe(ids[0]);
  expect(ids[2]).not.toBe(ids[0]);
  expect(fetch.mock.calls.some(([path]) => path.endsWith("trips"))).toBe(false);
});
it("returns to login after an expired read", async () => {
  auth(operator);
  render(
    <App
      gateway={{
        read: async () => {
          throw new HttpError(401, "");
        },
        execute: vi.fn(),
      }}
    />,
  );
  signIn();
  await screen.findByText(/نشست پایان یافت/);
  expect(sessionStorage.length).toBe(0);
  expect(screen.queryByText("پنل پشتیبانی")).toBeNull();
});

it("shows the login when the saved session is damaged", () => {
  sessionStorage.setItem("session", "{broken");
  render(<App />);
  expect(screen.getByRole("heading", { name: "ورود به حساب" })).toBeTruthy();
  expect(sessionStorage.getItem("session")).toBeNull();
});

it("signs in when the browser blocks storage", async () => {
  auth(passenger);
  const blocked = vi.spyOn(window, "sessionStorage", "get");
  blocked.mockImplementation(() => {
    throw new DOMException("blocked", "SecurityError");
  });
  render(<App />);
  signIn();
  expect(await screen.findByRole("button", { name: /A.*B/ })).toBeTruthy();
  blocked.mockRestore();
});

it("shows a way back when the page cannot be drawn", () => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  const Broken = () => {
    throw new Error("broken");
  };
  render(
    <ErrorBoundary>
      <Broken />
    </ErrorBoundary>,
  );
  expect(screen.getByRole("button", { name: "بارگذاری دوباره" })).toBeTruthy();
});

it("shows no empty bubble for an answer without text", () => {
  const answer = { id: "r", sender: "assistant" as const, content: "", at };
  const view = (status: "interrupted" | "streaming") => (
    <Chat
      user={passenger}
      run={vi.fn()}
      ticket={{ ...ticket, messages: [{ ...answer, status }] }}
    />
  );
  const { container, rerender } = render(view("streaming"));
  expect(container.querySelector("li [dir=auto]")).toBeTruthy();
  rerender(view("interrupted"));
  expect(container.querySelector("li [dir=auto]")).toBeNull();
  expect(container.querySelector("li")?.textContent).toContain("پاسخی نرسید");
});

it("removes an incomplete answer once it was tried again", () => {
  const message = (
    id: string,
    sender: "passenger" | "assistant",
    status: "complete" | "interrupted" | "failed" | "streaming" = "complete",
  ) => ({ id, sender, status, content: `text ${id}`, at });
  const view = (...messages: ReturnType<typeof message>[]) => (
    <Chat user={passenger} run={vi.fn()} ticket={{ ...ticket, messages }} />
  );
  const question = message("1", "passenger");
  const cut = message("2", "assistant", "interrupted");
  const { rerender } = render(view(question, cut));
  expect(screen.getByText("text 2")).toBeTruthy();

  const failed = message("3", "assistant", "failed");
  rerender(view(question, cut, failed, message("4", "assistant", "streaming")));
  expect(screen.queryByText("text 2")).toBeNull();
  expect(screen.queryByText("text 3")).toBeNull();
  expect(screen.getByText("text 4")).toBeTruthy();

  rerender(view(question, cut, message("5", "passenger")));
  expect(screen.getByText("text 2")).toBeTruthy();
});

it("says that a report is saved when the assistant did not start", async () => {
  const answer = auth(passenger);
  const server = fakeChatServer();
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) =>
    path.endsWith("/reply")
      ? Response.json({ error: { code: "busy" } }, { status: 503 })
      : (server.answer(path, init) ?? answer(path)),
  );
  render(<App />);
  signIn();
  fireEvent.click(await screen.findByRole("button", { name: /A.*B/ }));
  const form = screen.getByRole("form", { name: "ثبت گزارش و شروع گفتگو" });
  fireEvent.change(within(form).getByRole("textbox"), {
    target: { value: "bag" },
  });
  fireEvent.submit(form);
  await screen.findByRole("heading", { name: /C-101/ });
  expect((await screen.findByRole("alert")).textContent).toContain(
    "گزارش ثبت شد",
  );
  expect(
    await screen.findByRole("button", { name: "تلاش دوباره" }),
  ).toBeTruthy();
});

function serveOneItem() {
  const answer = auth(operator);
  const item = {
    id: "i",
    version: 1,
    status: "free",
    reservation: null,
    past_reservations: [],
    matches: [
      {
        id: "c",
        tracking_code: "C-14",
        item_type: "bag",
        status: "in_progress",
        assigned_operator: { id: "a", full_name: "Sara" },
        passenger: { id: "p", full_name: "Niloofar" },
        vehicle: { id: "v", plate: "12", model: "car", color: "red" },
        trip_ended_at: at,
        description: "black bag",
        last_message: { id: "m", content: "hi", created_at: at },
        reasons: ["same_vehicle"],
        shared_words: [],
      },
    ],
    reports: [
      {
        id: "report-id",
        tracking_code: "F-71",
        vehicle: { id: "v", plate: "12", model: "car", color: "red" },
        item_type: "bag",
        description: "bag",
        found_place: "seat",
        found_at: at,
        created_by: { id: "a", full_name: "Sara" },
        private_mark: null,
      },
    ],
  };
  vi.stubGlobal("fetch", async (path: string) => {
    if (path.includes("/items?"))
      return Response.json([item], { headers: { "X-Total-Count": "1" } });
    return path.endsWith("/items/i") ? Response.json(item) : answer(path);
  });
}

it("returns from a case to the item it was opened from", async () => {
  serveOneItem();
  render(<App gateway={{ read: readFrom(() => data), execute: vi.fn() }} />);
  signIn();
  fireEvent.click(await screen.findByRole("button", { name: "پرونده‌های من" }));
  fireEvent.click(screen.getByRole("button", { name: "وسایل پیداشده" }));
  fireEvent.change(screen.getByLabelText("نوع وسیله"), {
    target: { value: "bag" },
  });
  fireEvent.click(await screen.findByRole("button", { name: /F-71/ }));
  expect(window.location.pathname + window.location.search).toBe(
    "/items/i?kind=bag",
  );
  fireEvent.click(await screen.findByText("مشاهدهٔ پرونده"));
  await screen.findByRole("heading", { level: 2, name: /C-14/ });
  expect(window.location.pathname + window.location.search).toBe(
    "/cases/c?queue=mine",
  );
  fireEvent.click(screen.getByRole("button", { name: "بازگشت به صف" }));
  await screen.findByRole("heading", { level: 2, name: /F-71/ });
  expect(window.location.pathname + window.location.search).toBe(
    "/items/i?kind=bag",
  );
});

it("opens the shared address of a case after the login and after a reload", async () => {
  auth(operator);
  window.history.replaceState(null, "", "/cases/c?queue=closed");
  const gateway = { read: readFrom(() => data), execute: vi.fn() };
  render(<App gateway={gateway} />);
  signIn();
  await screen.findByRole("heading", { level: 2, name: /C-14/ });
  cleanup();
  render(<App gateway={gateway} />);
  await screen.findByRole("heading", { level: 2, name: /C-14/ });
  expect(
    screen.getByRole("button", { name: "بسته‌شده", pressed: true }),
  ).toBeTruthy();
  fireEvent.click(screen.getByText("خروج"));
  expect(window.location.pathname).toBe("/");
});

it("leads an address of another role to the cases", async () => {
  auth(passenger);
  window.history.replaceState(null, "", "/items/i");
  render(<App />);
  signIn();
  await screen.findByRole("button", { name: /A.*B/ });
  expect(window.location.pathname).toBe("/cases");
});

it("hides an old error after the page is left", async () => {
  auth(passenger);
  const refuse = async () => {
    throw new HttpError(503, "");
  };
  const read = async () => ({
    role: "passenger" as const,
    revision: ++revision,
    cases: [],
  });
  render(<App gateway={{ read, execute: refuse }} />);
  signIn();
  const row = await screen.findByRole("button", { name: /A.*B/ });
  fireEvent.click(row);
  const form = screen.getByRole("form", { name: "ثبت گزارش و شروع گفتگو" });
  fireEvent.change(within(form).getByRole("textbox"), {
    target: { value: "bag" },
  });
  fireEvent.submit(form);
  await screen.findByText(/سرور الان شلوغ است/);
  fireEvent.click(row);
  await waitFor(() => expect(screen.queryByRole("form")).toBeNull());
  expect(screen.queryByText(/سرور الان شلوغ است/)).toBeNull();
});
