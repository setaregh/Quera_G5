import { useEffect, useState, useRef, useCallback } from "react";
import { Footprints, LogOut, Route, MapPin, ArrowLeft } from "lucide-react";
import {
  login,
  logout,
  HttpError,
  request,
  errorText,
  type Session,
  type Trip,
} from "./api";
import {
  workflow,
  latest,
  time,
  types,
  states,
  type Workflow,
  type Snapshot,
  type Action,
  type Kind,
} from "./workflow";
import { Composer, Options, type Run } from "./shared";
import { Chat, Support } from "./Support";
import { Items } from "./Items";
function Brand() {
  return (
    <strong className="row text-xl">
      <Footprints size={32} />
      ردپا
    </strong>
  );
}
export function App({ gateway = workflow }: { gateway?: Workflow }) {
  const [session, set] = useState<Session>();
  const [notice, tell] = useState("");
  const [busy, wait] = useState(false);
  const expire = useCallback(() => {
    set(undefined);
    tell("نشست پایان یافت. دوباره وارد شوید.");
  }, []);
  useEffect(() => {
    if (session) {
      const timer = setTimeout(expire, session.expires - Date.now());
      return () => clearTimeout(timer);
    }
  }, [session, expire]);
  if (!session)
    return (
      <main className="entry">
        <section className="login">
          <aside>
            <Brand />
            <div>
              <Route size={88} strokeWidth={1.2} />
              <h1>چیزی در سفر جا گذاشتید؟</h1>
              <p>سفرتان را انتخاب کنید و پیگیری را از همان‌جا شروع کنید.</p>
            </div>
            <span>سامانهٔ پیگیری وسایل جامانده</span>
          </aside>
          <form
            className="grid gap-5"
            onSubmit={async (e) => {
              e.preventDefault();
              const data = new FormData(e.currentTarget);
              wait(true);
              tell("");
              try {
                set(
                  await login(
                    String(data.get("username")).trim(),
                    String(data.get("password")),
                  ),
                );
              } catch (e) {
                tell(errorText(e));
              } finally {
                wait(false);
              }
            }}
          >
            <h1>ورود به حساب</h1>
            <label>
              نام کاربری
              <input
                autoComplete="username"
                name="username"
                required
                maxLength={150}
                dir="auto"
              />
            </label>
            <label>
              رمز عبور
              <input
                type="password"
                name="password"
                autoComplete="current-password"
                required
                maxLength={1024}
                dir="ltr"
              />
            </label>
            {notice && <p role="alert">{notice}</p>}
            <button disabled={busy}>{busy ? "در حال ورود…" : "ورود"}</button>
          </form>
        </section>
      </main>
    );
  return (
    <>
      <header>
        <div className="wrap row justify-between">
          <Brand />
          <div className="row">
            {session.user.full_name}
            <button
              className="light"
              onClick={() => {
                set(undefined);
                tell("");
                wait(true);
                logout(session.token)
                  .catch(() =>
                    tell("خروج محلی انجام شد. لغو نشست روی سرور تأیید نشد."),
                  )
                  .finally(() => wait(false));
              }}
            >
              <LogOut size={16} />
              خروج
            </button>
          </div>
        </div>
      </header>
      <Workspace session={session} gateway={gateway} expire={expire} />
    </>
  );
}
const pending = new Map<string, { id: string; action: Action }>();
function Workspace({
  session,
  gateway,
  expire,
}: {
  session: Session;
  gateway?: Workflow;
  expire: () => void;
}) {
  const { user, token } = session;
  const [data, update] = useState<Snapshot>();
  const [error, fail] = useState("");
  const [issue, warn] = useState("");
  const [ticket, select] = useState("");
  const [inventory, show] = useState(false);
  const [saving, save] = useState(false);
  const lock = useRef(false);
  const alive = useRef(true);
  const accept = useCallback(
    (next: Snapshot) => {
      if (alive.current && next.role === user.role) {
        update((old) => latest(old, next));
        fail("");
      }
    },
    [user],
  );
  const handle = useCallback(
    (e: unknown) => {
      if (!alive.current) return;
      if (e instanceof HttpError && e.status === 401) expire();
      else fail(errorText(e));
    },
    [expire],
  );
  const refresh = useCallback(() => {
    if (gateway) gateway.read(session).then(accept).catch(handle);
  }, [gateway, session, accept, handle]);
  useEffect(() => {
    alive.current = true;
    refresh();
    const timer = gateway ? setInterval(refresh, 1000) : undefined;
    return () => {
      alive.current = false;
      clearInterval(timer);
    };
  }, [gateway, refresh]);
  const current = data?.cases.find((c) => c.id === ticket);
  const stream =
    current?.status === "assistant" || current?.status === "waiting"
      ? current.messages.find((m) => m.status === "streaming")?.id
      : undefined;
  useEffect(() => {
    if (!stream || !gateway?.stream) return;
    const controller = new AbortController();
    gateway.stream(session, stream, controller.signal, accept).catch((e) => {
      if (!controller.signal.aborted) handle(e);
    });
    return () => controller.abort();
  }, [gateway, stream, session, accept, handle]);
  const run: Run = async (action) => {
    if (!gateway || lock.current) return false;
    lock.current = true;
    save(true);
    warn("");
    const key = JSON.stringify([user.id, { ...action, version: undefined }]);
    const attempt = pending.get(key) ?? { id: crypto.randomUUID(), action };
    pending.set(key, attempt);
    try {
      const result = await gateway.execute(session, attempt.action, attempt.id);
      pending.delete(key);
      if (result.ticket) select(result.ticket);
      return true;
    } catch (e) {
      if (e instanceof HttpError && e.status < 500 && e.status !== 401)
        pending.delete(key);
      if (alive.current) {
        if (e instanceof HttpError && e.status === 401) expire();
        else warn(errorText(e));
      }
      return false;
    } finally {
      lock.current = false;
      save(false);
      refresh();
    }
  };
  const open = (id: string) => {
    select(id);
    show(false);
    warn("");
  };
  return (
    <main className="wrap grid gap-5 py-8">
      {user.role === "operator" && (
        <nav>
          <button aria-pressed={!inventory} onClick={() => show(false)}>
            پرونده‌ها
          </button>
          <button aria-pressed={inventory} onClick={() => show(true)}>
            وسایل پیداشده
          </button>
        </nav>
      )}
      {!gateway && (
        <p className="notice">
          سرویس پرونده‌ها و وسایل هنوز متصل نیست. امکان ثبت تغییرات وجود ندارد.
        </p>
      )}
      {gateway && !data && !error && <p>در حال دریافت پرونده‌ها…</p>}
      {error && (
        <p role="alert">
          {error} <button onClick={refresh}>تلاش دوباره</button>
        </p>
      )}
      {issue && <p role="alert">{issue}</p>}
      <fieldset disabled={saving} className="min-w-0">
        {user.role === "passenger" ? (
          current ? (
            <>
              <button className="light mb-4" onClick={() => open("")}>
                بازگشت به سفرها
              </button>
              <Chat ticket={current} user={user} run={run} />
            </>
          ) : (
            <Trips
              session={session}
              data={data}
              open={open}
              run={run}
              expire={expire}
            />
          )
        ) : inventory ? (
          <Items
            data={data?.role === "operator" ? data : undefined}
            user={user}
            run={run}
            open={open}
          />
        ) : (
          <Support
            data={data?.role === "operator" ? data : undefined}
            user={user}
            run={run}
            open={open}
            selected={ticket}
          />
        )}
      </fieldset>
    </main>
  );
}
function Trips({
  session,
  data,
  open,
  run,
  expire,
}: {
  session: Session;
  data?: Snapshot;
  open: (id: string) => void;
  run: Run;
  expire: () => void;
}) {
  const [trips, set] = useState<Trip[]>();
  const [error, fail] = useState("");
  const [attempt, retry] = useState(0);
  const [id, pick] = useState("");
  const [kind, choose] = useState<Kind>("earbuds");
  useEffect(() => {
    let active = true;
    fail("");
    request<Trip[]>("trips", session.token)
      .then((t) => {
        if (active) set(t);
      })
      .catch((e) => {
        if (active) {
          if (e instanceof HttpError && e.status === 401) expire();
          else fail(errorText(e));
        }
      });
    return () => {
      active = false;
    };
  }, [attempt, session, expire]);
  return (
    <section className="grid gap-4">
      <h1>سفرهای من</h1>
      {error ? (
        <p role="alert">
          {error}{" "}
          <button onClick={() => retry(attempt + 1)}>تلاش دوباره</button>
        </p>
      ) : !trips ? (
        "در حال دریافت سفرها…"
      ) : !trips.length ? (
        "هنوز سفری ثبت نشده است."
      ) : (
        trips.map((t) => (
          <article key={t.id}>
            <div className="row justify-between">
              <div>
                <h2 className="row">
                  <MapPin />
                  {t.origin}
                  <ArrowLeft size={18} />
                  {t.destination}
                </h2>
                <small>
                  {time(t.started_at)} تا {time(t.ended_at)}
                </small>
              </div>
              <button
                className="light"
                onClick={() => pick(id === t.id ? "" : t.id)}
              >
                {id === t.id ? "بستن فرم" : "گزارش جاماندگی"}
              </button>
            </div>
            {data?.cases
              .filter((c) => c.trip === t.id)
              .map((c) => (
                <button
                  key={c.id}
                  className="light mt-3"
                  onClick={() => open(c.id)}
                >
                  {c.code} · {types[c.kind]} · {states[c.status]}
                </button>
              ))}
            {id === t.id && (
              <div className="grid gap-3 mt-5">
                <label>
                  نوع وسیله
                  <select
                    value={kind}
                    onChange={(e) => choose(e.target.value as Kind)}
                  >
                    <Options />
                  </select>
                </label>
                <Composer
                  scope={[session.user.id, id, kind].join(":")}
                  label="ثبت گزارش و شروع گفتگو"
                  disabled={!data}
                  submit={(text) => run({ type: "open", trip: id, kind, text })}
                />
              </div>
            )}
          </article>
        ))
      )}
    </section>
  );
}
