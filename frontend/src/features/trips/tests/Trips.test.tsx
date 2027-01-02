import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import { createQueryClient } from "@/lib/query-client";
import { passengerUser, SignedIn } from "@/tests/SignedIn";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import type { Ticket } from "@/features/cases/types/case";
import {
  at,
  fakeChatServer,
  serverChat,
} from "@/features/trips/tests/fake-chat-server";
import { Trips } from "@/features/trips/components/Trips";

const ticket: Ticket = {
  id: "c",
  code: "C-15",
  trip: "t1",
  kind: "wallet",
  status: "assistant",
  version: 1,
  messages: [
    { id: "m", sender: "passenger", content: "hi", status: "complete", at },
  ],
};
const trip = (id: string, case_count = 0) => ({
  id,
  origin: "A" + id,
  destination: "B" + id,
  started_at: at,
  ended_at: at,
  case_count,
});
const page = (...cases: Ticket[]) => ({ cases, more: false });

function serve(trips = [trip("t1", 1), trip("t2")], chats = [serverChat()]) {
  const server = fakeChatServer(chats);
  const fetch = vi.fn(
    async (path: string, init?: RequestInit) =>
      server.answer(path, init) ?? Response.json(trips),
  );
  vi.stubGlobal("fetch", fetch);
  return fetch;
}
function view(
  props: Partial<Parameters<typeof Trips>[0]> = {},
  client?: QueryClient,
) {
  const trips = (
    <Trips
      list={page(ticket)}
      ready
      missing={false}
      retry={vi.fn()}
      actionError=""
      run={vi.fn(async () => true)}
      {...props}
    />
  );
  return (
    <SignedIn user={passengerUser}>
      {client ? (
        <QueryClientProvider client={client}>{trips}</QueryClientProvider>
      ) : (
        trips
      )}
    </SignedIn>
  );
}
const withoutCases = () => serve([trip("t1"), trip("t2")], []);
const openReport = async (route: RegExp) => {
  const row = await screen.findByRole("button", { name: route });
  fireEvent.click(row);
  return row;
};
const showTrips = async () =>
  fireEvent.click(await screen.findByRole("button", { name: "سفرهای من" }));

beforeEach(() => {
  window.history.replaceState(null, "", "/cases");
  serve();
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("opens a case from the list of cases", async () => {
  render(view());
  const row = await screen.findByRole("button", { name: /C-15/ });
  expect(row.textContent).toContain("At1");
  fireEvent.click(row);
  expect(window.location.pathname).toBe("/cases/c");
});

it("shows only the trips until the passenger has a case", async () => {
  withoutCases();
  render(view({ list: page() }));
  const row = await openReport(/At1/);
  expect(screen.getByRole("heading", { name: "سفرهای من" })).toBeTruthy();
  expect(screen.queryByRole("button", { name: "پرونده‌های من" })).toBeNull();
  const form = screen.getByRole("heading", { name: "گزارش وسیلهٔ جامانده" });
  expect(form.parentElement?.textContent).toContain("At1");
  expect(document.activeElement).toBe(form);
  fireEvent.click(screen.getByRole("button", { name: "بازگشت به فهرست" }));
  await waitFor(() => expect(screen.queryByRole("form")).toBeNull());
  expect(document.activeElement).toBe(row);
});

const casesOfTrip = (count: number) =>
  Array.from({ length: count }, (_, i) =>
    serverChat({ id: `c${i}`, trip_id: "t1", tracking_code: `C-${30 + i}` }),
  );
const rows = () => screen.getAllByRole("button", { name: /C-3/ });

it("loads the first cases of a trip, and the rest only when asked", async () => {
  const fetch = serve([trip("t1", 6)], casesOfTrip(6));
  render(view());
  await showTrips();
  const asked = () =>
    fetch.mock.calls.map(([path]) => path).filter((p) => p.includes("trip_id"));
  expect(asked()).toEqual([]);
  const row = await screen.findByRole("button", {
    name: /At1/,
    expanded: false,
  });
  fireEvent.click(row);
  await waitFor(() => expect(rows()).toHaveLength(4));
  expect(asked()).toEqual(["/api/v1/cases?trip_id=t1&limit=4&offset=0"]);

  const more = screen.getByRole<HTMLButtonElement>("button", {
    name: /نمایش ۲ پروندهٔ دیگر/,
  });
  const answer = fetch.getMockImplementation()!;
  let release = () => {};
  const held = new Promise<void>((resolve) => (release = resolve));
  fetch.mockImplementationOnce(async (path, init) => {
    await held;
    return answer(path, init);
  });
  fireEvent.click(more);
  await waitFor(() => expect(more.disabled).toBe(true));
  expect(more.querySelector(".animate-spin")).toBeTruthy();
  release();
  await waitFor(() => expect(rows()).toHaveLength(6));
  expect(asked().at(-1)).toBe("/api/v1/cases?trip_id=t1&limit=100&offset=4");

  const before = asked().length;
  fireEvent.click(screen.getByRole("button", { name: "نمایش کمتر" }));
  expect(rows()).toHaveLength(4);
  fireEvent.click(screen.getByRole("button", { name: /نمایش ۲/ }));
  await waitFor(() => expect(rows()).toHaveLength(6));
  expect(asked()).toHaveLength(before);

  fireEvent.click(rows()[0]);
  expect(window.location.pathname).toBe("/cases/c0");
  expect(rows()).toHaveLength(6);
  fireEvent.click(
    screen.getByRole("button", { name: "گزارش جدید برای این سفر" }),
  );
  expect(
    screen.getByRole("form", { name: "ثبت گزارش و شروع گفتگو" }),
  ).toBeTruthy();
});

it("shows cached cases at once when the list is drawn again", async () => {
  serve([trip("t1", 2)], casesOfTrip(2));
  const client = createQueryClient(() => {});
  render(view({}, client));
  await showTrips();
  fireEvent.click(await screen.findByRole("button", { name: /At1/ }));
  await waitFor(() => expect(rows()).toHaveLength(2));
  cleanup();
  render(view({}, client));
  await screen.findByRole("button", { name: /At1/, expanded: true });
  expect(rows()).toHaveLength(2);
});

it("offers another try when the cases of a trip cannot be loaded", async () => {
  const fetch = serve([trip("t1", 1)], casesOfTrip(1));
  render(view());
  await showTrips();
  const row = await screen.findByRole("button", { name: /At1/ });
  fetch.mockRejectedValueOnce(new TypeError());
  fireEvent.click(row);
  fireEvent.click(await screen.findByRole("button", { name: "تلاش دوباره" }));
  await waitFor(() => expect(rows()).toHaveLength(1));
});

it("keeps the description when another item type is chosen", async () => {
  const run = vi.fn(async () => true);
  withoutCases();
  render(view({ run, list: page() }));
  await openReport(/At1/);
  const box = screen.getByRole("textbox");
  const submit = screen.getByRole<HTMLButtonElement>("button", {
    name: "ثبت گزارش و شروع گفتگو",
  });
  fireEvent.change(box, { target: { value: "  " } });
  expect(submit.disabled).toBe(true);
  fireEvent.change(box, { target: { value: "blue bag" } });
  expect(submit.disabled).toBe(false);
  fireEvent.click(screen.getByRole("radio", { name: "کیف" }));
  expect(screen.getByDisplayValue("blue bag")).toBeTruthy();
  fireEvent.keyDown(box, { key: "Enter", shiftKey: true });
  expect(run).not.toHaveBeenCalled();
  fireEvent.keyDown(box, { key: "Enter" });
  await waitFor(() =>
    expect(run).toHaveBeenCalledWith({
      type: "open",
      trip: "t1",
      kind: "bag",
      text: "blue bag",
    }),
  );
});

it("keeps the report when saving fails or the form is closed", async () => {
  withoutCases();
  render(view({ run: vi.fn(async () => false), list: page() }));
  const row = await openReport(/At2/);
  fireEvent.click(screen.getByRole("radio", { name: "کلید" }));
  const box = screen.getByRole("textbox");
  fireEvent.change(box, { target: { value: "two keys" } });
  fireEvent.keyDown(box, { key: "Enter" });
  await screen.findByText("ثبت تأیید نشد");
  fireEvent.click(row);
  await waitFor(() => expect(screen.queryByRole("form")).toBeNull());
  expect(document.activeElement).toBe(row);
  await openReport(/At2/);
  expect(screen.getByDisplayValue("two keys")).toBeTruthy();
  expect(
    screen.getByRole<HTMLInputElement>("radio", { name: "کلید" }).checked,
  ).toBe(true);
});

it.each<[Ticket["status"], string, string?]>([
  ["assistant", "دستیار هوشمند"],
  ["waiting", "منتظر کارشناس"],
  ["in_progress", "در حال پیگیری", "Sara"],
  ["closed", "بسته‌شده", "Sara"],
])("tells the passenger who answers a case: %s", async (status, text, name) => {
  const owner = name ? { id: "a", name } : undefined;
  render(view({ current: { ...ticket, status, owner } }));
  const chat = within(screen.getByRole("article", { name: /C-15/ }));
  expect(chat.getByText(text)).toBeTruthy();
  expect(Boolean(chat.queryByText("Sara"))).toBe(Boolean(name));
  expect(Boolean(chat.queryByText("درخواست کارشناس"))).toBe(
    status === "assistant",
  );
  await screen.findByText(/At1/);
});

it("copies the tracking code and says when it cannot", async () => {
  const writeText = vi
    .fn()
    .mockResolvedValueOnce(undefined)
    .mockRejectedValueOnce(new Error("blocked"));
  vi.stubGlobal("navigator", { clipboard: { writeText } });
  render(view({ current: ticket }));
  const copy = screen.getByRole("button", { name: "کپی کد پیگیری" });
  fireEvent.click(copy);
  await screen.findByText("کپی شد");
  expect(writeText).toHaveBeenCalledWith("C-15");
  fireEvent.click(copy);
  await screen.findByText("کپی نشد");
});

it("offers another try when the trips cannot be loaded", async () => {
  const fetch = serve([], []);
  fetch.mockRejectedValueOnce(new TypeError());
  render(view({ list: page() }));
  fireEvent.click(await screen.findByRole("button", { name: "تلاش دوباره" }));
  expect(await screen.findByText("هنوز سفری ثبت نشده است.")).toBeTruthy();
});

it("shows the trips in pages", async () => {
  const trips = Array.from({ length: 12 }, (_, i) => trip(`-${i + 1}-`));
  serve(trips, []);
  render(view({ list: page() }));
  const list = await screen.findByRole("list", { name: "سفرها" });
  expect(within(list).getAllByRole("button")).toHaveLength(10);
  const previous = screen.getByRole<HTMLButtonElement>("button", {
    name: "قبلی",
  });
  const next = screen.getByRole<HTMLButtonElement>("button", { name: "بعدی" });
  expect(previous.disabled).toBe(true);
  fireEvent.click(next);
  expect(screen.getByRole("button", { name: /A-12-/ })).toBeTruthy();
  expect(screen.queryByRole("button", { name: /A-1-/ })).toBeNull();
  expect(next.disabled).toBe(true);
  expect(screen.getByText("۱۲ سفر")).toBeTruthy();
});

it("offers an answer when the assistant did not start", () => {
  const run = vi.fn(async () => true);
  render(view({ run, current: ticket }));
  fireEvent.click(screen.getByRole("button", { name: "تلاش دوباره" }));
  expect(run).toHaveBeenCalledWith(expect.objectContaining({ type: "retry" }));
});

it("lets a waiting passenger write, without asking the assistant again", () => {
  const unfinished = { ...ticket.messages[0], id: "r" };
  const current: Ticket = {
    ...ticket,
    status: "waiting",
    messages: [
      ...ticket.messages,
      { ...unfinished, sender: "assistant", status: "interrupted" },
    ],
  };
  const { rerender } = render(view({ current }));
  const log = within(screen.getByRole("log"));
  expect(log.getByText("در انتظار پیوستن کارشناس")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "تلاش دوباره" })).toBeNull();
  const box = screen.getByRole("textbox", { name: "ارسال پیام" });
  fireEvent.change(box, { target: { value: "navy blue" } });
  const send = screen.getByRole("button", { name: "ارسال پیام" });
  expect((send as HTMLButtonElement).disabled).toBe(false);

  rerender(view({ current: { ...current, status: "in_progress" } }));
  expect(log.queryByText("در انتظار پیوستن کارشناس")).toBeNull();
});

it("shows a spinner while the list and the chat are loading", async () => {
  const { rerender } = render(view({ list: undefined }));
  const list = screen.getByRole("region", { name: "سفرهای من" });
  expect(list.querySelector(".animate-spin")).toBeTruthy();
  expect(within(list).getByText("در حال دریافت")).toBeTruthy();
  rerender(view({ current: { ...ticket, messages: [], loading: true } }));
  const chat = screen.getByRole("log");
  expect(chat.querySelector(".animate-spin")).toBeTruthy();
  await screen.findByText("۱ پرونده");
  rerender(view({ current: ticket }));
  expect(document.querySelector(".animate-spin")).toBeNull();
});

it("opens a shared address of a trip, a report or an unknown case", async () => {
  const show = (address: string, props = {}) => {
    cleanup();
    window.history.replaceState(null, "", address);
    render(view({ list: page(), ...props }));
  };
  show("/trips/t2/report");
  const form = await screen.findByRole("heading", {
    name: "گزارش وسیلهٔ جامانده",
  });
  expect(form.parentElement?.textContent).toContain("At2");
  show("/trips?trip=t1");
  await screen.findByRole("button", { name: /At1/, expanded: true });
  show("/cases/gone");
  expect(screen.queryByText("این پرونده پیدا نشد.")).toBeNull();
  show("/cases/gone", { missing: true });
  expect(screen.getByText("این پرونده پیدا نشد.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "بازگشت به فهرست" }));
  expect(window.location.pathname).toBe("/cases");
  await screen.findByText("۱ پرونده");
});

it("says when the trip of a shared report address does not exist", async () => {
  serve();
  window.history.replaceState(null, "", "/trips/gone/report");
  render(view());
  expect(await screen.findByText("این سفر پیدا نشد.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "بازگشت به فهرست" }));
  expect(screen.queryByText("این سفر پیدا نشد.")).toBeNull();
});

it("offers another try when the opened chat cannot be read", async () => {
  serve();
  const retry = vi.fn();
  window.history.replaceState(null, "", "/cases/c");
  const loading = { ...ticket, messages: [], loading: true };
  render(view({ current: loading, chatError: "no answer", retry }));
  const failed = within(await screen.findByRole("alert"));
  expect(failed.getByText("no answer")).toBeTruthy();
  fireEvent.click(failed.getByRole("button", { name: "تلاش دوباره" }));
  expect(retry).toHaveBeenCalled();
  expect(screen.queryByRole("log")).toBeNull();
});
