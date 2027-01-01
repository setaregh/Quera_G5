import { useCallback, useEffect, useState } from "react";
import {
  errorText,
  HttpError,
  type Session,
  type Trip,
} from "../../shared/api";
import type { Ticket } from "../../shared/workflow";
import { listTripCases } from "./passenger-api";

export const FIRST_CASES = 4;
const REST_AT_ONCE = 100;

const caches = new WeakMap<Session, Map<string, Ticket[]>>();

function cacheOf(session: Session) {
  const cache = caches.get(session) ?? new Map<string, Ticket[]>();
  caches.set(session, cache);
  return cache;
}

function merge(known: Ticket[], loaded: Ticket[]) {
  const cases = new Map([...known, ...loaded].map((c) => [c.id, c]));
  return [...cases.values()].sort(
    (a, b) => Date.parse(b.created ?? "") - Date.parse(a.created ?? ""),
  );
}

export function useTripCases({
  session,
  trip,
  expanded,
  expire,
}: {
  session: Session;
  trip: Trip;
  expanded: boolean;
  expire: () => void;
}) {
  const cache = cacheOf(session);
  const [cases, setCases] = useState(cache.get(trip.id) ?? []);
  const [loading, setLoading] = useState<"list" | "rest">();
  const [error, setError] = useState("");

  const load = useCallback(
    async (part: "list" | "rest", limit: number, offset: number) => {
      setLoading(part);
      setError("");
      try {
        const loaded = await listTripCases(
          session.token,
          trip.id,
          limit,
          offset,
        );
        const known = merge(cache.get(trip.id) ?? [], loaded);
        cache.set(trip.id, known);
        setCases(known);
        return true;
      } catch (e) {
        if (e instanceof HttpError && e.status === 401) expire();
        else setError(errorText(e));
        return false;
      } finally {
        setLoading((current) => (current === part ? undefined : current));
      }
    },
    [session, trip.id, cache, expire],
  );
  const refresh = useCallback(() => {
    const known = cache.get(trip.id)?.length ?? 0;
    const limit = Math.min(Math.max(known, FIRST_CASES), REST_AT_ONCE);
    return load("list", limit, 0);
  }, [cache, trip.id, load]);

  useEffect(() => {
    if (expanded && trip.case_count) void refresh();
  }, [expanded, trip.case_count, refresh]);

  return {
    cases,
    loading,
    error,
    refresh,
    loadRest: () => load("rest", REST_AT_ONCE, cases.length),
  };
}
