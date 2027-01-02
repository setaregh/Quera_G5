import { operatorUser, SignedIn } from "@/tests/SignedIn";
import { afterEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import type { ServerItemDetail } from "@/features/inventory/types/server-item";
import { Items } from "@/features/inventory/components/Items";

const at = "2026-12-01T16:00:42.123456Z";
const sara = { id: "a", full_name: "Sara" };
const amir = { id: "b", full_name: "Amir" };
const car = {
  id: "car",
  plate: "۱۲ب۳۴۵",
  model: "پژو",
  color: "نقره‌ای",
  driver_name: "Ali",
};
const report = (code: string) => ({
  id: `report-${code}`,
  tracking_code: code,
  vehicle: car,
  item_type: "earbuds" as const,
  description: `case of ${code}`,
  found_place: "back seat",
  found_at: at,
  created_by: amir,
  private_mark: `mark of ${code}`,
});
const match = {
  id: "c",
  tracking_code: "C-14",
  item_type: "earbuds" as const,
  status: "in_progress" as const,
  assigned_operator: sara,
  passenger: { id: "p", full_name: "Niloofar" },
  vehicle: car,
  trip_ended_at: at,
  description: "black case",
  last_message: { id: "m1", content: "with a grey strap", created_at: at },
  reasons: ["same_vehicle" as const, "shared_words" as const],
  shared_words: ["case"],
};
const reservation = {
  id: "r",
  status: "active" as const,
  case: { id: "c", tracking_code: "C-14", assigned_operator: sara },
  reserve_reason: "same strap",
  reserved_by: sara,
  reserved_at: at,
  cancel_reason: null,
  ended_by: null,
  ended_at: null,
};
const first: ServerItemDetail = {
  id: "i71",
  version: 3,
  status: "free",
  reports: [report("F-71")],
  reservation: null,
  past_reservations: [],
  matches: [match],
};
const second: ServerItemDetail = {
  ...first,
  id: "i82",
  reports: [report("F-82")],
  matches: [],
};

function serve(items: ServerItemDetail[] = [second, first]) {
  const state = { items, status: 200, asked: [] as URLSearchParams[] };
  vi.stubGlobal("fetch", async (path: string) => {
    if (state.status !== 200)
      return Response.json({}, { status: state.status });
    const [route, query] = path.split("?");
    if (route.endsWith("/items")) {
      const asked = new URLSearchParams(query);
      state.asked.push(asked);
      const code = asked.get("tracking_code")?.toUpperCase();
      const found = state.items.filter(
        ({ reports }) => !code || reports.some((r) => r.tracking_code === code),
      );
      return Response.json(found, {
        headers: { "X-Total-Count": String(found.length) },
      });
    }
    const item = state.items.find(({ id }) => route.endsWith(`/items/${id}`));
    return item
      ? Response.json(item)
      : Response.json({ error: { code: "item_not_found" } }, { status: 404 });
  });
  return state;
}

function show({ saved = true, actionError = "", selected = "" } = {}) {
  const run = vi.fn(async (_action: unknown) => saved);
  const openCase = vi.fn();
  const expire = vi.fn();
  window.history.replaceState(null, "", `/items/${selected}`);
  render(
    <SignedIn user={operatorUser} expire={expire}>
      <Items
        run={run}
        openCase={openCase}
        clearReported={vi.fn()}
        actionError={actionError}
      />
    </SignedIn>,
  );
  return { run, openCase, expire };
}

const openItem = async (code: string) => {
  fireEvent.click(
    await screen.findByRole("button", {
      name: new RegExp(code),
      pressed: false,
    }),
  );
  await screen.findByRole("heading", { level: 2, name: new RegExp(code) });
};
const click = (name: string | RegExp) =>
  fireEvent.click(screen.getByRole("button", { name }));
const isDisabled = (name: string) =>
  (screen.getByRole("button", { name }) as HTMLButtonElement).disabled;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("asks the server for the chosen code, car, type and status", async () => {
  const server = serve();
  show();
  expect(await screen.findByText("۲ وسیله")).toBeTruthy();
  for (const [label, value] of [
    ["کد گزارش", "f-71"],
    ["ماشین یا پلاک", "پژو"],
    ["نوع وسیله", "bag"],
    ["وضعیت", "reserved"],
  ])
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  await screen.findByText("۱ وسیله");
  expect(Object.fromEntries(server.asked.at(-1)!)).toEqual({
    limit: "20",
    offset: "0",
    tracking_code: "f-71",
    vehicle: "پژو",
    item_type: "bag",
    status: "reserved",
  });
});

it("shows the report, its private mark and why a case is similar", async () => {
  serve();
  const { openCase } = show();
  await openItem("F-71");
  expect(screen.getByText("mark of F-71")).toBeTruthy();
  expect(screen.getByText("black case")).toBeTruthy();
  expect(screen.getByText("with a grey strap")).toBeTruthy();
  const reasons = within(screen.getByRole("list", { name: "دلیل شباهت" }));
  expect(reasons.getByText("همان ماشین")).toBeTruthy();
  expect(reasons.getByText("کلمهٔ مشترک: case")).toBeTruthy();
  click("مشاهدهٔ پرونده");
  expect(openCase).toHaveBeenCalledWith("c");
});

it("reserves with a reason, and only after the newest message was read", async () => {
  const server = serve();
  const { run } = show();
  await openItem("F-71");
  click("رزرو برای این پرونده");
  expect(isDisabled("رزرو شود")).toBe(true);
  fireEvent.change(screen.getByLabelText("دلیل رزرو"), {
    target: { value: "same strap" },
  });
  expect(isDisabled("رزرو شود")).toBe(false);

  const newer = { id: "m2", content: "It is navy blue", created_at: at };
  server.items = [
    second,
    { ...first, matches: [{ ...match, last_message: newer }] },
  ];
  await screen.findByText(/همین حالا پیام جدیدی/, {}, { timeout: 3000 });
  expect(isDisabled("رزرو شود")).toBe(true);
  click("پیام جدید را خواندم");
  click("رزرو شود");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(run).toHaveBeenCalledExactlyOnceWith({
    type: "reserve",
    ticket: "c",
    item: "i71",
    reason: "same strap",
    seen: "m2",
  });
});

it("keeps the window and says why the reservation failed", async () => {
  serve();
  show({ saved: false, actionError: "وسیله رزرو شده است." });
  await openItem("F-71");
  expect(screen.queryByText("وسیله رزرو شده است.")).toBeNull();
  click("رزرو برای این پرونده");
  fireEvent.change(screen.getByLabelText("دلیل رزرو"), {
    target: { value: "same" },
  });
  click("رزرو شود");
  expect(await screen.findByText("وسیله رزرو شده است.")).toBeTruthy();
  expect(screen.getByDisplayValue("same")).toBeTruthy();
});

it.each([
  [{ assigned_operator: amir }, "مسئول این پرونده Amir است."],
  [
    { status: "waiting" as const, assigned_operator: null },
    "برای رزرو، اول پرونده را باز کنید و بپذیرید.",
  ],
])("offers no reservation for %o", async (change, reason) => {
  serve([{ ...first, matches: [{ ...match, ...change }] }]);
  show({ selected: "i71" });
  expect(await screen.findByText(reason)).toBeTruthy();
  expect(screen.queryByText("رزرو برای این پرونده")).toBeNull();
});

it("records a delivery, or a cancellation with its reason", async () => {
  serve([{ ...first, status: "reserved", reservation }]);
  const { run } = show({ selected: "i71" });
  await screen.findByText("same strap");
  expect(screen.queryByText("رزرو برای این پرونده")).toBeNull();
  click("لغو رزرو");
  expect(isDisabled("رزرو لغو شود")).toBe(true);
  fireEvent.change(screen.getByLabelText("دلیل لغو"), {
    target: { value: "wrong strap" },
  });
  click("رزرو لغو شود");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  click("ثبت تحویل");
  click("تحویل شد");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(run.mock.calls.map(([action]) => action)).toEqual([
    { type: "cancel", ticket: "c", reservation: "r", reason: "wrong strap" },
    { type: "deliver", ticket: "c", reservation: "r" },
  ]);
});

it("lets only the owner of the case end its reservation", async () => {
  const owned = { ...reservation.case, assigned_operator: amir };
  serve([
    {
      ...first,
      status: "reserved",
      reservation: { ...reservation, case: owned },
    },
  ]);
  show({ selected: "i71" });
  await screen.findByText("same strap");
  expect(screen.queryByText("ثبت تحویل")).toBeNull();
  expect(screen.queryByText("لغو رزرو")).toBeNull();
});

it("merges with the item of a second code after showing it", async () => {
  serve();
  const { run } = show();
  await openItem("F-71");
  click("ادغام با گزارش دیگر");
  const box = screen.getByLabelText("کد گزارش دوم");
  const type = (value: string) => fireEvent.change(box, { target: { value } });
  type("F-99");
  await screen.findByText("وسیله‌ای با این کد پیدا نشد.");
  type("F-71");
  await screen.findByText("این کد از قبل برای همین وسیله ثبت شده است.");
  expect(isDisabled("ادغام شوند")).toBe(true);
  type("F-82");
  expect(await screen.findByText("case of F-82")).toBeTruthy();
  click("ادغام شوند");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(run).toHaveBeenCalledExactlyOnceWith({
    type: "merge",
    item: "i71",
    other: "i82",
  });
});

it("follows the page of a merged item to the one that is left", async () => {
  const server = serve();
  show();
  await openItem("F-82");
  server.items = [
    { ...second, id: "i71", reports: [report("F-71"), report("F-82")] },
  ];
  vi.stubGlobal("fetch", async (path: string) =>
    Response.json(path.includes("?") ? server.items : server.items[0]),
  );
  await screen.findByRole(
    "heading",
    { level: 2, name: /F-71 \/ F-82/ },
    { timeout: 3000 },
  );
  expect(screen.getByRole("button", { pressed: true }).textContent).toContain(
    "F-71 / F-82",
  );
});

it("corrects a report without touching the rest", async () => {
  const server = serve();
  const { run } = show();
  await openItem("F-71");
  click("ویرایش گزارش F-71");
  fireEvent.change(screen.getByLabelText("توضیحات راننده"), {
    target: { value: "blue case" },
  });
  click("ذخیرهٔ تغییرات");
  await screen.findByText("mark of F-71");
  expect(run).toHaveBeenCalledExactlyOnceWith({
    type: "edit",
    report: "report-F-71",
    itemVersion: 3,
    fields: {
      vehicle: "car",
      kind: "earbuds",
      description: "blue case",
      place: "back seat",
      found: at,
      mark: "mark of F-71",
    },
  });

  click("ویرایش گزارش F-71");
  server.items = [second, { ...first, version: 4 }];
  await screen.findByText(/انصراف بدهید/, {}, { timeout: 3000 });
  expect(isDisabled("ذخیرهٔ تغییرات")).toBe(true);
});

it("refuses a time in the future", async () => {
  serve();
  show({ selected: "i71" });
  await screen.findByText("mark of F-71");
  click("ویرایش گزارش F-71");
  vi.setSystemTime(new Date("2026-11-30T12:00:00Z"));
  fireEvent.change(screen.getByLabelText("ساعت پیدا شدن"), {
    target: { value: "23:59" },
  });
  expect(screen.getByText(/نمی‌تواند در آینده باشد/)).toBeTruthy();
  expect(isDisabled("ذخیرهٔ تغییرات")).toBe(true);
  vi.useRealTimers();
});

it("explains an empty list, a missing item and a failed read", async () => {
  const server = serve([]);
  show({ selected: "gone" });
  expect(await screen.findByText("هنوز وسیله‌ای ثبت نشده است.")).toBeTruthy();
  expect(await screen.findByText("این وسیله پیدا نشد.")).toBeTruthy();
  server.status = 500;
  const retry = await screen.findByRole(
    "button",
    { name: "تلاش دوباره" },
    { timeout: 3000 },
  );
  server.status = 200;
  fireEvent.click(retry);
  await waitFor(() => expect(screen.queryByText("تلاش دوباره")).toBeNull());
});

it("returns to the login when the session has ended", async () => {
  serve().status = 401;
  const { expire } = show();
  await waitFor(() => expect(expire).toHaveBeenCalled());
});

it("offers another try instead of loading forever when an item cannot be read", async () => {
  const server = serve();
  server.status = 500;
  show({ selected: "i71" });
  const retries = await screen.findAllByRole("button", {
    name: "تلاش دوباره",
  });
  expect(retries).toHaveLength(2);
  expect(screen.getAllByText(/مشکلی در سرور پیش آمد/)).toHaveLength(2);
  expect(document.querySelector(".animate-spin")).toBeNull();
  server.status = 200;
  fireEvent.click(retries[1]);
  await screen.findByRole("heading", { level: 2, name: /F-71/ });
});
