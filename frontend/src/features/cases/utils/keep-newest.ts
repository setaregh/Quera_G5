import { replaceEqualDeep } from "@tanstack/react-query";
import type { Ticket } from "@/features/cases/types/case";
import { isOlder } from "./is-older";

export function keepNewest(shown: unknown, next: unknown) {
  const old = shown as Ticket | null | undefined;
  const found = next as Ticket | null;
  if (old && (!found || isOlder(found, old))) return old;
  return replaceEqualDeep(old, found);
}
