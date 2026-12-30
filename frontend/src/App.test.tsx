// @vitest-environment jsdom
import { afterEach, expect, it, vi } from "vitest";
import {
  render,
  screen,
  fireEvent,
  cleanup,
  waitFor,
} from "@testing-library/react";
import { App } from "./App";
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
  fireEvent.click(screen.getByText("توقف پاسخ"));
  rerender(view("interrupted"));
  fireEvent.click(screen.getByText("تلاش دوباره"));
  fireEvent.click(screen.getByText("درخواست کارشناس"));
  expect(run.mock.calls.map(([a]) => a.type)).toEqual([
    "stop",
    "retry",
    "escalate",
  ]);
  expect(run.mock.calls[1][0].message).toBe("m");
});
it("keeps an edited summary when an old model result arrives", async () => {
  const read = vi.fn<Workflow["read"]>();
  const draft = {
    id: "d",
    text: "old",
    status: "draft" as const,
    stale: false,
  };
  read
    .mockResolvedValueOnce({ ...data, cases: [{ ...ticket, summary: draft }] })
    .mockResolvedValue({
      ...data,
      revision: 2,
      cases: [{ ...ticket, summary: { ...draft, text: "late", stale: true } }],
    });
  auth(operator);
  render(<App gateway={{ read, execute: vi.fn() }} />);
  signIn();
  fireEvent.click(await screen.findByText("پرونده‌های من"));
  fireEvent.click(await screen.findByText(/C-14/));
  fireEvent.change(screen.getByLabelText("متن خلاصه"), {
    target: { value: "edited" },
  });
  await screen.findByText(/قدیمی/, {}, { timeout: 3000 });
  expect(screen.getByDisplayValue("edited")).toBeTruthy();
  expect((screen.getByText("تأیید") as HTMLButtonElement).disabled).toBe(true);
});
import { Chat } from "./Support";
import { Items } from "./Items";
import { Composer } from "./shared";
import {
  latest,
  type Snapshot,
  type StaffCase,
  type Workflow,
} from "./workflow";
import { HttpError, type User } from "./api";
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
  vehicle: "car",
  ended: at,
  owner: { id: "a", name: "Sara" },
  status: "in_progress",
  notes: ["private"],
  history: [],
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
  items: [],
  staff: [],
};
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
function auth(user: User) {
  const fetch = vi.fn(async (path: string) =>
    path.endsWith("logout")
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
it("uses bearer for passenger trips and logout, never persists the token", async () => {
  const fetch = auth(passenger);
  render(<App />);
  signIn();
  await screen.findByText("گزارش جاماندگی");
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/trips",
    expect.objectContaining({ headers: { Authorization: "Bearer sample" } }),
  );
  expect(localStorage.length + sessionStorage.length).toBe(0);
  fireEvent.click(screen.getByText("خروج"));
  expect(fetch).toHaveBeenCalledWith(
    "/api/v1/auth/logout",
    expect.objectContaining({
      method: "POST",
      headers: { Authorization: "Bearer sample" },
    }),
  );
});
it("shows invalid login without granting access", async () => {
  vi.stubGlobal("fetch", async () =>
    Response.json({ error: {} }, { status: 401 }),
  );
  render(<App />);
  signIn();
  expect((await screen.findByRole("alert")).textContent).toContain("درست نیست");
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
  await screen.findByText("ثبت شد");
  expect(submit).toHaveBeenCalledTimes(1);
});
it("reuses the action ID on uncertain acknowledgement, then rotates it", async () => {
  const fetch = auth(operator);
  const execute = vi
    .fn<Workflow["execute"]>()
    .mockRejectedValueOnce(new TypeError())
    .mockResolvedValue({});
  render(<App gateway={{ read: async () => data, execute }} />);
  signIn();
  fireEvent.click(await screen.findByText("پرونده‌های من"));
  fireEvent.click(await screen.findByText(/C-14/));
  const box = screen.getByLabelText("ارسال پاسخ به مسافر");
  const send = () => fireEvent.keyDown(box, { key: "Enter" });
  fireEvent.change(box, { target: { value: "hi" } });
  send();
  await screen.findByText("ثبت تأیید نشد");
  send();
  await screen.findByText("ثبت شد");
  fireEvent.change(box, { target: { value: "hi" } });
  send();
  await waitFor(() => expect(execute).toHaveBeenCalledTimes(3));
  const ids = execute.mock.calls.map((x) => x[2]);
  expect(ids[1]).toBe(ids[0]);
  expect(ids[2]).not.toBe(ids[0]);
  expect(fetch.mock.calls.some(([path]) => path.endsWith("trips"))).toBe(false);
});
it("binds cancellation to the active reservation, and searches both report codes", () => {
  const run = vi.fn();
  const reports = ["F-71", "F-82"].map((code) => ({
    code,
    vehicle: "car",
    mark: "secret",
    found: at,
    place: "seat",
    description: "blue",
    kind: ticket.kind,
  }));
  render(
    <Items
      user={operator}
      run={run}
      open={vi.fn()}
      data={{
        ...data,
        items: [
          {
            id: "i",
            reports,
            status: "reserved",
            version: 3,
            matches: [],
            reservation: { id: "r1", ticket: "c" },
          },
        ],
      }}
    />,
  );
  for (const code of ["F-71", "F-82"]) {
    fireEvent.change(screen.getByLabelText("کد گزارش"), {
      target: { value: code },
    });
    expect(screen.getByText("F-71 / F-82")).toBeTruthy();
  }
  expect((screen.getByText("لغو رزرو") as HTMLButtonElement).disabled).toBe(
    true,
  );
  fireEvent.change(screen.getByLabelText(/دلیل/), {
    target: { value: "wrong" },
  });
  fireEvent.click(screen.getByText("لغو رزرو"));
  expect(run).toHaveBeenCalledWith(
    expect.objectContaining({ reservation: "r1", reason: "wrong" }),
  );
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
  expect(screen.queryByText("پنل پشتیبانی")).toBeNull();
});
