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
import { useState } from "react";
import { Support } from "@/features/support/components/Support";
import { CaseSummary } from "@/features/support/components/CaseSummary";
import { firstView } from "@/features/support/constants/case-list";
import type { ChatSummary } from "@/features/support/types/summary";
import type { StaffCase } from "@/features/support/types/staff-case";
import { fakeCaseList } from "./fake-case-list";

const at = "2026-12-01T16:00:00Z";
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
  held: [],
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

const noErrors = { list: "", ticket: "", summary: "", staff: "" };
function show(
  selected = "c",
  cases = [ticket],
  {
    saved = true,
    actionError = "",
    staff = colleagues,
    errors = noErrors,
    missing = false,
  }: Partial<{
    saved: boolean;
    actionError: string;
    staff: typeof colleagues | null;
    errors: typeof noErrors;
    missing: boolean;
  }> = {},
) {
  const run = vi.fn(async () => saved);
  const open = vi.fn();
  const openItem = vi.fn();
  function Panel() {
    const [view, changeView] = useState(firstView);
    return (
      <Support
        user={operatorUser}
        run={run}
        open={open}
        back={vi.fn()}
        openItem={openItem}
        selected={selected}
        ticket={cases.find(({ id }) => id === selected)}
        missing={missing}
        view={view}
        changeView={changeView}
        list={fakeCaseList(cases, view, operatorUser.id)}
        ready
        staff={staff ?? undefined}
        errors={errors}
        actionError={actionError}
        retry={vi.fn()}
      />
    );
  }
  render(
    <SignedIn user={operatorUser}>
      <Panel />
    </SignedIn>,
  );
  return { run, open, openItem };
}

afterEach(cleanup);

it("shows which item is reserved for the case and opens it", () => {
  const { openItem } = show("c", [
    {
      ...ticket,
      held: [
        { item: "i", codes: ["F-71", "F-82"], kind: "bag", status: "active" },
      ],
    },
  ]);
  expect(screen.getByText("F-71 / F-82")).toBeTruthy();
  expect(screen.getByText("رزروشده")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "مشاهدهٔ وسیله" }));
  expect(openItem).toHaveBeenCalledWith("i");
});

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

const written: ChatSummary = {
  id: "s1",
  text: { details: "black case", points: "no mark", question: "any mark?" },
  status: "draft",
  stale: false,
};
const edited = { ...written.text, details: "navy case" };
function showSummary(
  summary: StaffCase["summary"],
  changes: Partial<StaffCase> = {},
) {
  const run = vi.fn(async () => true);
  const view = (next: StaffCase["summary"]) => (
    <SignedIn user={operatorUser}>
      <CaseSummary
        c={{ ...ticket, ...changes, summary: next }}
        run={run}
        error=""
        readError=""
        retry={vi.fn()}
      />
    </SignedIn>
  );
  const { rerender } = render(view(summary));
  fireEvent.click(screen.getByRole("button", { name: /خلاصهٔ گفتگو/ }));
  return {
    run,
    update: (next: StaffCase["summary"]) => rerender(view(next)),
  };
}
const details = () =>
  screen.getByLabelText<HTMLTextAreaElement>("مشخصات وسیله");
const edit = (value: string) =>
  fireEvent.change(details(), { target: { value } });
const button = (name: string) =>
  screen.queryByRole<HTMLButtonElement>("button", { name });

it("opens the summary from the case header and keeps edits when it closes", () => {
  showSummary(written);
  edit("navy case");
  fireEvent.click(screen.getByRole("button", { name: "بستن پنجره" }));
  expect(screen.queryByRole("dialog")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "خلاصهٔ گفتگو" }));
  expect(details().value).toBe("navy case");
});

it("asks for a summary with one click and waits for it", () => {
  const { run, update } = showSummary(null);
  expect(run.mock.calls).toEqual([[{ type: "summarize", ticket: "c" }]]);
  const empty = { details: "", points: "", question: "" };
  update({ ...written, text: empty, status: "generating" });
  expect(screen.getByText("در حال تهیهٔ خلاصه…")).toBeTruthy();
  expect(button("تهیهٔ خلاصهٔ جدید")).toBeNull();
  update(written);
  expect(screen.getByDisplayValue("any mark?")).toBeTruthy();
});

it("starts nothing by itself unless an open case has no summary", () => {
  for (const [summary, status] of [
    [undefined, "in_progress"],
    [null, "closed"],
    [{ ...written, status: "failed" }, "in_progress"],
  ] as const) {
    const { run } = showSummary(summary, { status });
    expect(run).not.toHaveBeenCalled();
    cleanup();
  }
});

it("approves the summary as the operator edited it", async () => {
  const { run, update } = showSummary(written);
  edit("  ");
  expect(button("تأیید")?.disabled).toBe(true);
  edit("navy case");
  fireEvent.click(screen.getByRole("button", { name: "تأیید" }));
  expect(run).toHaveBeenCalledWith({
    type: "approve",
    ticket: "c",
    summary: "s1",
    text: edited,
  });
  update({
    ...written,
    text: edited,
    status: "approved",
    reviewer: "Amir",
    reviewedAt: at,
  });
  await waitFor(() => expect(button("تأیید")).toBeNull());
  expect(screen.getByText("تأیید شده")).toBeTruthy();
  expect(screen.getByText("Amir")).toBeTruthy();
  expect(screen.getByText("navy case")).toBeTruthy();
  expect(screen.queryByText(/محفوظ است/)).toBeNull();
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("rejects a summary and offers a new one", () => {
  const { run, update } = showSummary(written);
  fireEvent.click(screen.getByRole("button", { name: "رد" }));
  expect(run).toHaveBeenCalledWith({
    type: "reject",
    ticket: "c",
    summary: "s1",
  });
  update({ ...written, status: "rejected" });
  expect(screen.getByText("رد شده")).toBeTruthy();
  expect(screen.queryByText("black case")).toBeNull();
  expect(button("تهیهٔ خلاصهٔ جدید")).toBeTruthy();
});

it("warns about an old summary and does not let it be approved", () => {
  const { update } = showSummary(written);
  edit("navy case");
  update({ ...written, stale: true });
  expect(screen.getByText(/پیام جدیدی فرستاده/)).toBeTruthy();
  expect(button("تأیید")?.disabled).toBe(true);
  expect(details().value).toBe("navy case");
  fireEvent.click(screen.getByRole("button", { name: "بستن پنجره" }));
  expect(
    screen.getByRole("button", { name: /خلاصهٔ گفتگو.*قدیمی/ }),
  ).toBeTruthy();
});

it("never replaces edited text with a newer summary", () => {
  const { run, update } = showSummary(written);
  edit("navy case");
  const newer = {
    ...written,
    id: "s2",
    text: { ...written.text, details: "from the model" },
  };
  update({ ...newer, status: "generating" });
  expect(screen.getByText("navy case")).toBeTruthy();
  update(newer);
  expect(screen.getByText("navy case")).toBeTruthy();
  expect(screen.queryByText("from the model")).toBeNull();
  expect(button("تأیید")).toBeNull();

  fireEvent.click(screen.getByRole("button", { name: "ادامه با متن من" }));
  expect(details().value).toBe("navy case");
  fireEvent.click(screen.getByRole("button", { name: "تأیید" }));
  expect(run).toHaveBeenCalledWith(
    expect.objectContaining({ summary: "s2", text: edited }),
  );
});

it("shows the newer summary when the operator drops the edits", () => {
  const { update } = showSummary(written);
  edit("navy case");
  const text = { ...written.text, details: "from the model" };
  update({ ...written, id: "s2", text });
  fireEvent.click(screen.getByRole("button", { name: "مشاهدهٔ خلاصهٔ جدید" }));
  expect(details().value).toBe("from the model");
});

it("sends the operator back to the chat when the model fails", () => {
  showSummary({ ...written, status: "failed" });
  expect(screen.getByText(/از روی گفتگو ادامه دهید/)).toBeTruthy();
  expect(button("تهیهٔ خلاصهٔ جدید")).toBeTruthy();
});

it("keeps showing the approved summary when a newer one fails", () => {
  const lastApproved: ChatSummary = {
    ...written,
    id: "s0",
    text: edited,
    status: "approved",
    stale: true,
  };
  const failed = { ...written, status: "failed" as const, lastApproved };
  const { update } = showSummary(failed);
  const approved = within(
    screen.getByRole("region", { name: "آخرین خلاصهٔ تأییدشده" }),
  );
  expect(approved.getByText("navy case")).toBeTruthy();
  expect(approved.getByText("قدیمی")).toBeTruthy();
  update({ ...written, lastApproved });
  expect(screen.queryByText("آخرین خلاصهٔ تأییدشده")).toBeNull();
  expect(details().value).toBe("black case");
});

it("only shows the summary of a closed case", () => {
  showSummary(written, { status: "closed" });
  expect(screen.getByText("black case")).toBeTruthy();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(button("تأیید")).toBeNull();
  expect(button("تهیهٔ خلاصهٔ جدید")).toBeNull();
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

it("does not say there is no colleague before the list has arrived", () => {
  const open = (errors = noErrors) => {
    cleanup();
    show("c", [{ ...ticket, loading: false }], { staff: null, errors });
    fireEvent.click(screen.getByRole("button", { name: "واگذاری" }));
    return within(screen.getByRole("dialog"));
  };
  const loading = open();
  expect(loading.getByText("در حال دریافت فهرست همکاران…")).toBeTruthy();
  expect(loading.queryByText(/همکار دیگری/)).toBeNull();
  const failed = open({ ...noErrors, staff: "no answer" });
  expect(failed.getByText("no answer")).toBeTruthy();
  expect(failed.queryByText("در حال دریافت فهرست همکاران…")).toBeNull();
});

it("offers another try when the opened case or its summary cannot be read", () => {
  const errors = { ...noErrors, ticket: "no case", summary: "no summary" };
  show("c", [{ ...ticket, loading: true }], { errors });
  expect(screen.getByRole("alert").textContent).toContain("no case");
  expect(screen.queryByRole("log")).toBeNull();
  cleanup();
  show("c", [{ ...ticket, summary: undefined }], {
    errors: { ...noErrors, summary: "no summary" },
  });
  fireEvent.click(screen.getByRole("button", { name: "خلاصهٔ گفتگو" }));
  const dialog = within(screen.getByRole("dialog"));
  expect(dialog.getByText("no summary")).toBeTruthy();
  expect(dialog.getByRole("button", { name: "تلاش دوباره" })).toBeTruthy();
  expect(dialog.queryByText("در حال دریافت خلاصه")).toBeNull();
});
