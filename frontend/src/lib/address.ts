import { useMemo, useSyncExternalStore } from "react";

const MOVED = "address-moved";
const LAST_PAGE = 500;

const currentHref = () => window.location.pathname + window.location.search;

function subscribe(listen: () => void) {
  window.addEventListener("popstate", listen);
  window.addEventListener(MOVED, listen);
  return () => {
    window.removeEventListener("popstate", listen);
    window.removeEventListener(MOVED, listen);
  };
}

export type Address = {
  href: string;
  path: string[];
  query: URLSearchParams;
};

export function useAddress(): Address {
  const href = useSyncExternalStore(subscribe, currentHref);
  return useMemo(() => {
    const [path, search] = href.split("?");
    return {
      href,
      path: path.split("/").filter(Boolean),
      query: new URLSearchParams(search),
    };
  }, [href]);
}

export function addressOf(
  path: string,
  params: Record<string, string | number | undefined> = {},
) {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(params))
    if (value) query.set(name, String(value));
  const search = query.toString();
  return search ? `${path}?${search}` : path;
}

export function go(href: string, { replace = false } = {}) {
  if (href === currentHref()) return;
  if (replace) window.history.replaceState(window.history.state, "", href);
  else window.history.pushState({ cameFromApp: true }, "", href);
  window.dispatchEvent(new Event(MOVED));
}

export function goBack(fallback: string) {
  if (window.history.state?.cameFromApp) window.history.back();
  else go(fallback, { replace: true });
}

export function pageIn(query: URLSearchParams, name = "page") {
  const page = Number(query.get(name));
  return Number.isInteger(page) && page > 0 && page <= LAST_PAGE ? page : 1;
}

export function choiceIn<T extends string>(
  query: URLSearchParams,
  name: string,
  choices: Record<T, unknown>,
): T | "" {
  const value = query.get(name) ?? "";
  return Object.hasOwn(choices, value) ? (value as T) : "";
}
