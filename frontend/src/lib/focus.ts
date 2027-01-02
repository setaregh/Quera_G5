let focused: HTMLElement | undefined;

export const focusHeading = () =>
  document
    .querySelector<HTMLElement>(
      "#main-content [data-case-heading], #main-content h1",
    )
    ?.focus();

export function rememberFocus() {
  const { activeElement, body } = document;
  focused =
    activeElement instanceof HTMLElement && activeElement !== body
      ? activeElement
      : undefined;
}

export function restoreFocus() {
  const previous = focused;
  focused = undefined;
  if (!previous || document.activeElement !== document.body) return;
  if (previous.isConnected && !previous.matches(":disabled")) previous.focus();
  else focusHeading();
}
