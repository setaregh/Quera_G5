import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { useAddress } from "../../shared/address";
import { errorText, HttpError, type Session } from "../../shared/api";
import {
  latest,
  type Action,
  type CaseView,
  type Reported,
  type Run,
  type Snapshot,
  type Workflow,
} from "../../shared/workflow";

const pending = new Map<string, { id: string; action: Action }>();
export function useWorkspace({
  session,
  gateway,
  expire,
  selectedTicket,
  caseView,
  onSaved,
}: {
  session: Session;
  gateway?: Workflow;
  expire: () => void;
  selectedTicket: string;
  caseView: CaseView;
  onSaved: (saved: { ticket?: string; reported?: Reported }) => void;
}) {
  const { user } = session;
  const page = useAddress().path.join("/");
  const [snapshot, setSnapshot] = useState<Snapshot>();
  const [readError, setReadError] = useState("");
  const [actionError, setActionError] = useState({ page, text: "" });
  const openCase = useRef(selectedTicket);
  const [reported, setReported] = useState<Reported>();
  const [saving, setSaving] = useState(false);
  const lock = useRef(false);
  const alive = useRef(true);
  useLayoutEffect(() => {
    openCase.current = selectedTicket;
  }, [selectedTicket]);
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
    gateway
      .read(session, caseView, selectedTicket)
      .then(acceptSnapshot)
      .catch((error) => {
        if (
          selectedTicket === openCase.current ||
          (error instanceof HttpError && error.status === 401)
        )
          handleReadError(error);
      });
  }, [
    gateway,
    session,
    caseView,
    selectedTicket,
    acceptSnapshot,
    handleReadError,
  ]);
  useEffect(() => {
    alive.current = true;
    refresh();
    const timer = gateway ? setInterval(refresh, 1000) : undefined;
    return () => {
      alive.current = false;
      clearInterval(timer);
    };
  }, [gateway, refresh]);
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
    setActionError({ page, text: "" });
    const key = JSON.stringify([user.id, { ...action, version: undefined }]);
    const attempt = pending.get(key) ?? { id: crypto.randomUUID(), action };
    pending.set(key, attempt);
    try {
      const result = await gateway.execute(session, attempt.action, attempt.id);
      pending.delete(key);
      setReported(result.reported);
      onSaved(result);
      if (
        result.replyError instanceof HttpError &&
        result.replyError.status === 401
      )
        expire();
      else if (result.replyError)
        setActionError({
          page: `cases/${result.ticket}`,
          text: "گزارش ثبت شد. دریافت پاسخ دستیار را دوباره امتحان کنید.",
        });
      return true;
    } catch (e) {
      if (e instanceof HttpError && e.status < 500 && e.status !== 401)
        pending.delete(key);
      if (alive.current) {
        if (e instanceof HttpError && e.status === 401) expire();
        else setActionError({ page, text: errorText(e) });
      }
      return false;
    } finally {
      lock.current = false;
      setSaving(false);
      refresh();
    }
  };

  return {
    snapshot,
    reported,
    clearReported: () => setReported(undefined),
    readError,
    actionError: actionError.page === page ? actionError.text : "",
    currentTicket,
    saving,
    refresh,
    run,
  };
}
