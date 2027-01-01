import { useLayoutEffect, useRef, useState } from "react";
import { Plus, StickyNote, X } from "lucide-react";
import { Button, Dialog } from "../../../design-system";
import type { User } from "../../../shared/api";
import type { Run, StaffCase } from "../../../shared/workflow";
import { Composer } from "../../cases/Composer";
import { useDraft } from "../../cases/useDraft";
import { NoteList } from "./NoteList";

const shownNotes = 3;
const shownCharacters = 80;
const shownLines = 3;

const isLong = (text: string) =>
  text.length > shownCharacters || text.split("\n").length > shownLines;

export function CaseNotes({
  c,
  user,
  run,
}: {
  c: StaffCase;
  user: User;
  run: Run;
}) {
  const scope = user.id + ":" + c.id + ":note";
  const [draft] = useDraft(scope);
  const [writing, write] = useState(Boolean(draft));
  const toggle = useRef<HTMLButtonElement>(null);
  const justSaved = useRef(false);
  useLayoutEffect(() => {
    if (writing || !justSaved.current) return;
    justSaved.current = false;
    toggle.current?.focus();
  }, [writing]);
  const [showingAll, showAll] = useState(false);
  const notes = [...c.notes].sort((a, b) => b.at.localeCompare(a.at));
  const latest = notes.slice(0, shownNotes);
  const hasMore =
    notes.length > shownNotes || latest.some((note) => isLong(note.text));
  const count = notes.length.toLocaleString("fa-IR");

  return (
    <section className="grid gap-3" aria-label="یادداشت داخلی">
      <div className="flex min-h-8 items-center gap-2">
        <StickyNote className="text-primary" size={18} aria-hidden="true" />
        <h3 className="font-medium">یادداشت داخلی</h3>
        {notes.length > 0 && (
          <span className="rounded-lg bg-neutral-bg px-2 text-sm text-muted">
            {count}
          </span>
        )}
        {c.status !== "closed" && (
          <Button
            ref={toggle}
            variant={writing ? "quiet" : "primary"}
            size="icon"
            className="ms-auto"
            aria-label={writing ? "بستن یادداشت جدید" : "افزودن یادداشت"}
            onClick={() => write(!writing)}
          >
            {writing ? (
              <X size={14} aria-hidden="true" />
            ) : (
              <Plus size={14} aria-hidden="true" />
            )}
          </Button>
        )}
      </div>
      {c.status !== "closed" && writing && (
        <Composer
          small
          autoFocus={!draft}
          scope={scope}
          label="یادداشت جدید"
          placeholder="یادداشت جدید…"
          disabled={false}
          submit={async (text) => {
            const saved = await run({
              ticket: c.id,
              version: c.version,
              type: "note",
              text,
            });
            if (saved) {
              justSaved.current = true;
              write(false);
            }
            return saved;
          }}
        />
      )}
      {notes.length === 0 && !writing && (
        <p className="text-sm text-muted">هنوز یادداشتی ثبت نشده است.</p>
      )}
      <NoteList notes={latest} shortened />
      {hasMore && (
        <Button
          variant="quiet"
          size="compact"
          aria-haspopup="dialog"
          onClick={() => showAll(true)}
        >
          مشاهدهٔ همهٔ یادداشت‌ها ({count})
        </Button>
      )}
      {showingAll && (
        <Dialog
          wide
          title={`یادداشت‌های ${c.code}`}
          onClose={() => showAll(false)}
        >
          {() => (
            <div
              className="max-h-[60vh] overflow-y-auto scrollbar-soft"
              tabIndex={0}
              role="region"
              aria-label="همهٔ یادداشت‌ها"
            >
              <NoteList notes={notes} />
            </div>
          )}
        </Dialog>
      )}
    </section>
  );
}
