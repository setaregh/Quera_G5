import { formatTime } from "@/lib/format-time";
import type { StaffCase } from "@/features/support/types/staff-case";

export function NoteList({
  notes,
  shortened = false,
}: {
  notes: StaffCase["notes"];
  shortened?: boolean;
}) {
  return (
    <ol role="list">
      {notes.map((note) => (
        <li
          key={note.at + note.author + note.text}
          className="relative flex gap-3 pb-4 text-sm before:absolute before:start-1 before:top-5 before:-bottom-1 before:w-px before:bg-field last:pb-0 last:before:hidden"
        >
          <span
            className="mt-2 size-2 flex-none rounded-full bg-primary"
            aria-hidden="true"
          />
          <div className="min-w-0 flex-1">
            <span className="flex min-h-6 flex-wrap items-center justify-between gap-x-2">
              <strong className="font-medium">
                <bdi>{note.author}</bdi>
              </strong>
              <time className="text-xs text-muted" dateTime={note.at}>
                {formatTime(note.at)}
              </time>
            </span>
            <div className="mt-1 rounded-control border border-line/60 bg-canvas/50 px-3 py-1.5">
              <p
                className={`leading-6 wrap-anywhere whitespace-pre-wrap ${shortened ? "line-clamp-3" : ""}`}
                dir="auto"
              >
                {note.text}
              </p>
            </div>
          </div>
        </li>
      ))}
    </ol>
  );
}
