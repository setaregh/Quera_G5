import { useCallback, useEffect, useRef, useState } from "react";
import { errorText, HttpError, type Session } from "../../shared/api";
import {
  firstView,
  latest,
  type Action,
  type Run,
  type Snapshot,
  type Workflow,
} from "../../shared/workflow";

const pending = new Map<string, { id: string; action: Action }>();
export function useWorkspace({
  session,
  gateway,
  expire,
}: {
  session: Session;
  gateway?: Workflow;
  expire: () => void;
}) {
  const { user } = session;
  const [snapshot, setSnapshot] = useState<Snapshot>();
  const [readError, setReadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [selectedTicket, setSelectedTicket] = useState("");
  const [caseView, setCaseView] = useState(firstView);
  const openCase = useRef("");
  const [reportCode, setReportCode] = useState("");
  const [saving, setSaving] = useState(false);
  const lock = useRef(false);
  const alive = useRef(true);
  const acceptSnapshot = useCallback(
    (next: Snapshot) => {
      if (alive.current && next.role === user.role) {
        setSnapshot((old) => latest(old, next));
        setReadError("");
      }
    },
    [user],
  );
  const handleReadError = useCallback(
    (e: unknown) => {
      if (!alive.current) return;
      if (e instanceof HttpError && e.status === 401) expire();
      else setReadError(errorText(e));
    },
    [expire],
  );
  const refresh = useCallback(() => {
    if (!gateway) return;
    const requestedCase = openCase.current;
    const relevant = () =>
      user.role === "operator" || requestedCase === openCase.current;
    gateway
      .read(session, caseView, requestedCase)
      .then((next) => {
        if (relevant()) acceptSnapshot(next);
      })
      .catch((error) => {
        if (relevant() || (error instanceof HttpError && error.status === 401))
          handleReadError(error);
      });
  }, [gateway, session, caseView, acceptSnapshot, handleReadError, user.role]);
  useEffect(() => {
    alive.current = true;
    refresh();
    const timer =
      gateway && (user.role === "operator" || selectedTicket)
        ? setInterval(refresh, 1000)
        : undefined;
    return () => {
      alive.current = false;
      clearInterval(timer);
    };
  }, [gateway, refresh, user.role, selectedTicket]);
  const currentTicket = snapshot?.cases.find((c) => c.id === selectedTicket);
  const stream =
    currentTicket?.status === "assistant" || currentTicket?.status === "waiting"
      ? currentTicket.messages.find((m) => m.status === "streaming")?.id
      : undefined;
  useEffect(() => {
    if (!stream || !gateway?.stream) return;
    const controller = new AbortController();
    gateway
      .stream(
        session,
        selectedTicket,
        stream,
        controller.signal,
        acceptSnapshot,
      )
      .catch((e) => {
        if (!controller.signal.aborted) handleReadError(e);
      });
    return () => controller.abort();
  }, [
    gateway,
    selectedTicket,
    stream,
    session,
    acceptSnapshot,
    handleReadError,
  ]);
  const run: Run = async (action) => {
    if (!gateway || lock.current) return false;
    lock.current = true;
    setSaving(true);
    setActionError("");
    const key = JSON.stringify([user.id, { ...action, version: undefined }]);
    const attempt = pending.get(key) ?? { id: crypto.randomUUID(), action };
    pending.set(key, attempt);
    try {
      const result = await gateway.execute(session, attempt.action, attempt.id);
      pending.delete(key);
      if (result.reportCode) setReportCode(result.reportCode);
      if (result.ticket) selectTicket(result.ticket);
      if (
        result.replyError instanceof HttpError &&
        result.replyError.status === 401
      )
        expire();
      else if (result.replyError)
        setActionError(
          "گزارش ثبت شد. دریافت پاسخ دستیار را دوباره امتحان کنید.",
        );
      return true;
    } catch (e) {
      if (e instanceof HttpError && e.status < 500 && e.status !== 401)
        pending.delete(key);
      if (alive.current) {
        if (e instanceof HttpError && e.status === 401) expire();
        else setActionError(errorText(e));
      }
      return false;
    } finally {
      lock.current = false;
      setSaving(false);
      if (openCase.current === selectedTicket) refresh();
    }
  };
  function selectTicket(id: string) {
    openCase.current = id;
    setSelectedTicket(id);
  }
  function openTicket(id: string) {
    selectTicket(id);
    setActionError("");
  }

  return {
    snapshot,
    reportCode,
    readError,
    actionError,
    selectedTicket,
    currentTicket,
    saving,
    caseView,
    setCaseView,
    refresh,
    run,
    openTicket,
  };
}
