import { useCallback, useEffect, useRef, useState } from "react";
import {
  errorText,
  HttpError,
  isNotFound,
  type Session,
} from "../../../shared/api";
import { getItem, listItems, type ItemView } from "./inventory-api";
import type { FoundItem, ItemDetails } from "./item";

const REFRESH_EVERY = 1000;
type ListRead = { view: ItemView; items: FoundItem[]; total: number };
type ItemRead = { asked: string; item?: ItemDetails };

export function useInventory({
  session,
  expire,
  view,
  selected,
  saving,
}: {
  session: Session;
  expire: () => void;
  view: ItemView;
  selected: string;
  saving: boolean;
}) {
  const [list, setList] = useState<ListRead>();
  const [read, setRead] = useState<ItemRead>();
  const [error, setError] = useState("");
  const started = useRef(0);
  const shown = useRef({ list: 0, item: 0 });

  const refresh = useCallback(async () => {
    const turn = ++started.current;
    const isNewest = (part: "list" | "item") => {
      if (turn < shown.current[part]) return false;
      shown.current[part] = turn;
      return true;
    };
    const loadList = async () => {
      const found = await listItems(session.token, view);
      if (isNewest("list")) setList({ view, ...found });
    };
    const loadItem = async () => {
      if (!selected) return;
      try {
        const item = await getItem(session.token, selected);
        if (isNewest("item")) setRead({ asked: selected, item });
      } catch (e) {
        if (!isNotFound(e)) throw e;
        if (isNewest("item")) setRead({ asked: selected });
      }
    };
    try {
      await Promise.all([loadList(), loadItem()]);
      setError("");
    } catch (e) {
      if (e instanceof HttpError && e.status === 401) expire();
      else setError(errorText(e));
    }
  }, [session, expire, view, selected]);

  useEffect(() => {
    if (saving) return;
    void refresh();
    const timer = setInterval(() => void refresh(), REFRESH_EVERY);
    return () => clearInterval(timer);
  }, [refresh, saving]);

  const current = read?.asked === selected ? read : undefined;
  return {
    list: list?.view === view ? list : undefined,
    item: current?.item,
    missing: Boolean(current && !current.item),
    error,
    refresh,
  };
}
