// @vitest-environment jsdom
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { useState } from "react";
import type { User } from "../../../shared/api";
import { Support } from "./Support";
import { firstView, type StaffCase } from "../../../shared/workflow";
import { fakeCasePage } from "./fakeCasePage";

const at = "2026-12-01T16:00:00Z";
const sara: User = {
  id: "a",
  role: "operator",
  full_name: "Sara",
  username: "sara",
};
const ticket: StaffCase = {
  id: "c",
  trip: "t",
  version: 1,
  kind: "bag",
  code: "C-14",
  passenger: "Niloofar",
  vehicle: { name: "Peugeot", plate: "12", driver: "Ali" },
  ended: at,
  owner: { id: "a", name: "Sara" },
  status: "in_progress",
  notes: [
    { author: "Sara", text: "first note", at },
    { author: "Amir", text: "second note", at },
  ],
  history: [
    { type: "handed_off", actor: "Amir", to: "Sara", at },
    {
      type: "reservation_cancelled",
      actor: "Sara",
      reason: "wrong strap",
      at,
    },
  ],
  messages: (["passenger", "assistant", "operator", "system"] as const).map(
    (sender) => ({
      id: sender,
      sender,
      content: `from ${sender}`,
      status: "complete",
      at,
    }),
  ),
};

const colleagues = [
  { id: "a", name: "Sara" },
  { id: "b", name: "Amir" },
];

function show(
  selected = "c",
  cases = [ticket],
  { saved = true, actionError = "", staff = colleagues } = {},
) {
  const run = vi.fn(async () => saved);
  const open = vi.fn();
  function Panel() {
    const [view, changeView] = useState(firstView);
    return (
      <Support
        user={sara}
        run={run}
        open={open}
        selected={selected}
        view={view}
        changeView={changeView}
        connected
        readError=""
        actionError={actionError}
        retry={vi.fn()}
        data={{
          role: "operator",
          revision: 1,
          cases,
          list: fakeCasePage(cases, view, sara.id),
          items: [],
          staff,
        }}
      />
    );
  }
  render(<Panel />);
  return { run, open };
}

beforeEach(() => {
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  HTMLDialogElement.prototype.close = function () {
    this.open = false;
    this.dispatchEvent(new Event("close"));
  };
});
afterEach(cleanup);

it("names the sender of every message", () => {
  show();
  const names = {
    passenger: "مسافر",
    assistant: "دستیار هوشمند",
    operator: "کارشناس",
    system: "سامانه",
  };
  for (const [sender, name] of Object.entries(names)) {
    const message = screen.getByText(`from ${sender}`).closest("li")!;
    expect(within(message).getByText(name)).toBeTruthy();
  }
});

it("shows who reported the loss", () => {
  show();
  expect(screen.getByText("Niloofar")).toBeTruthy();
});

it("shows notes one by one, and the history with its reasons", () => {
  show();
  const note = screen.getByText("second note").closest("li")!;
  expect(within(note).getByText("Amir")).toBeTruthy();
  expect(within(note).queryByText("first note")).toBeNull();
  expect(screen.getByText("واگذاری پرونده به Sara")).toBeTruthy();
  expect(screen.getByText("wrong strap")).toBeTruthy();
});

it("hands a case off only after the operator picks a colleague and confirms", async () => {
  const { run } = show();
  expect(screen.queryByLabelText("واگذاری به")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "واگذاری" }));
  expect(document.activeElement).toBe(screen.getByLabelText("واگذاری به"));
  const confirm = () => screen.getByText<HTMLButtonElement>("واگذار شود");
  expect(confirm().disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("واگذاری به"), {
    target: { value: "b" },
  });

  fireEvent.click(screen.getByText("انصراف"));
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(run).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("button", { name: "واگذاری" }));
  fireEvent.click(confirm());
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(run).toHaveBeenCalledExactlyOnceWith(
    expect.objectContaining({ type: "handoff", to: "b" }),
  );
});

it("closes a case only after the operator gives a reason and confirms", async () => {
  const { run } = show();
  fireEvent.click(screen.getByRole("button", { name: "بستن پرونده" }));
  expect(document.activeElement).toBe(screen.getByLabelText("دلیل بستن"));
  const confirm = screen.getByText<HTMLButtonElement>("بسته شود");
  expect(confirm.disabled).toBe(true);
  fireEvent.change(screen.getByLabelText("دلیل بستن"), {
    target: { value: "not found" },
  });
  expect(run).not.toHaveBeenCalled();

  fireEvent.click(confirm);
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(run).toHaveBeenCalledExactlyOnceWith(
    expect.objectContaining({ type: "close", text: "not found" }),
  );
});

it("lists the cases in the order of the server and opens the chosen one", () => {
  const waiting = (id: string, sent: string): StaffCase => ({
    ...ticket,
    id,
    code: id,
    owner: undefined,
    status: "waiting",
    messages: [{ ...ticket.messages[0], at: sent }],
  });
  const { open } = show("", [
    waiting("C-21", "2026-12-02T16:00:00Z"),
    waiting("C-22", "2026-12-01T16:00:00Z"),
  ]);
  const rows = within(
    screen.getByRole("list", { name: "پرونده‌ها" }),
  ).getAllByRole("listitem");
  expect(rows.map((row) => row.textContent?.match(/C-\d+/)?.[0])).toEqual([
    "C-21",
    "C-22",
  ]);
  expect(within(rows[0]).getByText("Niloofar")).toBeTruthy();
  expect(within(rows[0]).queryByText(/from passenger/)).toBeNull();
  expect(screen.queryByText("تاریخچه")).toBeNull();
  fireEvent.click(within(rows[1]).getByRole("button"));
  expect(open).toHaveBeenCalledWith("C-22");
});

it("opens the summary from the case header and keeps edits when it closes", () => {
  const draft = {
    id: "d",
    text: "draft",
    status: "draft",
    stale: false,
  } as const;
  show("c", [{ ...ticket, summary: draft }]);
  expect(screen.queryByLabelText("متن خلاصه")).toBeNull();

  const button = screen.getByRole("button", { name: "خلاصهٔ گفتگو" });
  fireEvent.click(button);
  fireEvent.change(screen.getByLabelText("متن خلاصه"), {
    target: { value: "edited" },
  });
  fireEvent.click(screen.getByRole("button", { name: "بستن پنجره" }));
  expect(screen.queryByRole("dialog")).toBeNull();

  fireEvent.click(button);
  expect(screen.getByDisplayValue("edited")).toBeTruthy();
});

it("shows the three newest notes and the rest in a window", () => {
  const notes = [1, 2, 3, 4, 5].map((day) => ({
    author: "Sara",
    text: `note ${day}`,
    at: `2026-12-0${day}T16:00:00Z`,
  }));
  show("c", [{ ...ticket, notes }]);
  const texts = (root: HTMLElement) =>
    within(root)
      .getAllByText(/^note \d$/)
      .map((note) => note.textContent);
  expect(texts(document.body)).toEqual(["note 5", "note 4", "note 3"]);

  fireEvent.click(
    screen.getByRole("button", { name: /مشاهدهٔ همهٔ یادداشت‌ها/ }),
  );
  expect(texts(screen.getByRole("dialog"))).toEqual([
    "note 5",
    "note 4",
    "note 3",
    "note 2",
    "note 1",
  ]);
});

it("opens the note box from the plus button and closes it after saving", async () => {
  const { run } = show();
  expect(screen.queryByRole("textbox", { name: "یادداشت جدید" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "افزودن یادداشت" }));
  const box = screen.getByRole("textbox", { name: "یادداشت جدید" });
  expect(document.activeElement).toBe(box);
  fireEvent.change(box, { target: { value: "called the driver" } });
  fireEvent.click(screen.getByRole("button", { name: "یادداشت جدید" }));
  await waitFor(() =>
    expect(screen.queryByRole("textbox", { name: "یادداشت جدید" })).toBeNull(),
  );
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: "افزودن یادداشت" }),
  );
  expect(run).toHaveBeenCalledExactlyOnceWith(
    expect.objectContaining({ type: "note", text: "called the driver" }),
  );
});

it("keeps the window, the reason and the error when closing fails", async () => {
  show("c", [ticket], { saved: false, actionError: "server is down" });
  fireEvent.click(screen.getByRole("button", { name: "بستن پرونده" }));
  const dialog = within(screen.getByRole("dialog"));
  expect(dialog.queryByText("server is down")).toBeNull();
  fireEvent.change(dialog.getByLabelText("دلیل بستن"), {
    target: { value: "not found" },
  });
  fireEvent.click(dialog.getByText("بسته شود"));
  expect(await dialog.findByText("server is down")).toBeTruthy();
  expect(dialog.getByDisplayValue("not found")).toBeTruthy();
});

it("says when there is no colleague to hand a case to", () => {
  show("c", [ticket], { staff: [colleagues[0]] });
  fireEvent.click(screen.getByRole("button", { name: "واگذاری" }));
  expect(screen.getByText("همکار دیگری برای واگذاری نیست.")).toBeTruthy();
});

it("explains every empty part of the panel", () => {
  show("c", [{ ...ticket, messages: [], notes: [], history: [] }]);
  expect(screen.getByText("پرونده‌ای منتظر کارشناس نیست.")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "بسته‌شده" }));
  expect(screen.getByText("پروندهٔ بسته‌شده‌ای نیست.")).toBeTruthy();
  expect(screen.getByText("هنوز پیامی ثبت نشده است.")).toBeTruthy();
  expect(screen.getByText("هنوز یادداشتی ثبت نشده است.")).toBeTruthy();
  expect(screen.getByText("هنوز رویدادی ثبت نشده است.")).toBeTruthy();
});

it("shows long lists in pages and starts again on another list", () => {
  const waiting = Array.from({ length: 45 }, (_, i) => ({
    ...ticket,
    id: `w${i}`,
    code: `W-${i}`,
    owner: undefined,
    status: "waiting" as const,
  }));
  show("", [...waiting, ticket]);
  const rows = () =>
    within(screen.getByRole("list", { name: "پرونده‌ها" })).getAllByRole(
      "listitem",
    );
  const button = (name: string) =>
    screen.getByRole<HTMLButtonElement>("button", { name });
  expect(rows()).toHaveLength(20);
  expect(screen.getByText("۴۵ پرونده")).toBeTruthy();
  expect(button("قبلی").disabled).toBe(true);

  fireEvent.click(button("بعدی"));
  expect(screen.getByText("صفحهٔ ۲")).toBeTruthy();
  fireEvent.click(button("بعدی"));
  expect(rows()).toHaveLength(5);
  expect(screen.getByText("صفحهٔ ۳")).toBeTruthy();
  expect(screen.getByText("۴۵ پرونده")).toBeTruthy();
  expect(button("بعدی").disabled).toBe(true);

  fireEvent.click(button("پرونده‌های من"));
  expect(rows()).toHaveLength(1);
  expect(screen.getByText("۱ پرونده")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "بعدی" })).toBeNull();
});
