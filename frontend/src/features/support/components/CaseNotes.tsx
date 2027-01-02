import {
  SHOWN_CHARACTERS,
  SHOWN_LINES,
  SHOWN_NOTES,
} from "@/features/support/constants/notes";
import { useLayoutEffect, useRef, useState } from "react";
import { Plus, StickyNote, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/Modal";
import type { User } from "@/features/auth/types/session";
import type { RunSupportAction } from "@/features/support/types/support-action";
import type { StaffCase } from "@/features/support/types/staff-case";
import { Composer } from "@/features/cases/components/Composer";
import { useDraft } from "@/features/cases/hooks/useDraft";
import { NoteList } from "./NoteList";

const isLong = (text: string) =>
  text.length > SHOWN_CHARACTERS || text.split("\n").length > SHOWN_LINES;

export function CaseNotes({
  c,
  user,
  run,
}: {
  c: StaffCase;
  user: User;
  run: RunSupportAction;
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
  const latest = notes.slice(0, SHOWN_NOTES);
  const hasMore =
    notes.length > SHOWN_NOTES || latest.some((note) => isLong(note.text));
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
            variant={writing ? "secondary" : "default"}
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
          variant="secondary"
          size="sm"
          aria-haspopup="dialog"
          onClick={() => showAll(true)}
        >
          مشاهدهٔ همهٔ یادداشت‌ها ({count})
        </Button>
      )}
      {showingAll && (
        <Modal
          wide
          title={`یادداشت‌های ${c.code}`}
          onClose={() => showAll(false)}
        >
          <div
            className="max-h-[60vh] overflow-y-auto scrollbar-soft"
            tabIndex={0}
            role="region"
            aria-label="همهٔ یادداشت‌ها"
          >
            <NoteList notes={notes} />
          </div>
        </Modal>
      )}
    </section>
  );
}
