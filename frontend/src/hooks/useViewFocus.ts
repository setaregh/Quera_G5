import {
  createContext,
  useContext,
  useLayoutEffect,
  type RefObject,
} from "react";

export const ViewContext = createContext<RefObject<string>>({ current: "" });

const CASE = "case:";
export const caseFocusView = (id?: string) => (id ? CASE + id : "overview");

export function useViewFocus(view: string) {
  const shown = useContext(ViewContext);
  useLayoutEffect(() => {
    const previous = shown.current;
    shown.current = view;
    if (!previous || previous === view) return;
    const main = document.getElementById("main-content");
    const closedCase = view === "overview" && previous.startsWith(CASE);
    const row = closedCase
      ? main?.querySelector<HTMLElement>("[data-queue-return-focus]")
      : undefined;
    const heading = main?.querySelector<HTMLElement>(
      view.startsWith(CASE) ? "[data-case-heading]" : "h1",
    );
    (row ?? heading)?.focus();
  }, [shown, view]);
}
