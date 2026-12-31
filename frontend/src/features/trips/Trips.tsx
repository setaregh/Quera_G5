import { useEffect, useId, useState, type ReactNode } from "react";
import { ArrowLeft, MapPin } from "lucide-react";
import {
  errorText,
  HttpError,
  request,
  type Session,
  type Trip,
} from "../../shared/api";
import {
  states,
  time,
  types,
  type Kind,
  type Run,
  type Snapshot,
  type Ticket,
} from "../../shared/workflow";
import { Composer } from "../cases/Composer";
import { Button, Card, Field, InlineAlert, Select } from "../../design-system";
import { Options } from "../../shared/components/Options";

function TripCard({
  trip,
  cases,
  openCase,
  toggleReport,
  children,
}: {
  trip: Trip;
  cases?: Ticket[];
  openCase: (id: string) => void;
  toggleReport: () => void;
  children: ReactNode;
}) {
  const reportId = useId();
  const headingId = useId();
  const expanded = Boolean(children);
  return (
    <Card aria-labelledby={headingId}>
      <div className="flex flex-wrap items-center gap-3 justify-between">
        <div>
          <h2
            className="flex flex-wrap items-center gap-3 text-section font-bold"
            id={headingId}
          >
            <MapPin className="text-primary" aria-hidden="true" />
            {trip.origin}
            <ArrowLeft className="text-primary" size={18} aria-hidden="true" />
            <span className="sr-only">به</span>
            {trip.destination}
          </h2>
          <small className="text-muted">
            <time dateTime={trip.started_at}>{time(trip.started_at)}</time> تا{" "}
            <time dateTime={trip.ended_at}>{time(trip.ended_at)}</time>
          </small>
        </div>
        <Button
          variant="soft"
          onClick={toggleReport}
          aria-expanded={expanded}
          aria-controls={reportId}
          aria-describedby={headingId}
        >
          {expanded ? "بستن فرم" : "گزارش جاماندگی"}
        </Button>
      </div>
      {cases?.map((ticket) => (
        <Button
          key={ticket.id}
          variant="soft"
          className="mt-3"
          onClick={() => openCase(ticket.id)}
        >
          <bdi>{ticket.code}</bdi> · {types[ticket.kind]} ·{" "}
          {states[ticket.status]}
        </Button>
      ))}
      <div id={reportId} hidden={!expanded}>
        {children}
      </div>
    </Card>
  );
}

export function Trips({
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
  const [reportTripId, setReportTripId] = useState("");
  const [kind, setKind] = useState<Kind>("earbuds");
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
      <h1 className="text-page font-bold" tabIndex={-1}>
        سفرهای من
      </h1>
      <p
        role="status"
        className={error || trips?.length ? "sr-only" : undefined}
      >
        {!error &&
          (!trips
            ? "در حال دریافت سفرها…"
            : !trips.length
              ? "هنوز سفری ثبت نشده است."
              : "")}
      </p>
      {error ? (
        <div className="flex flex-wrap items-center gap-3">
          <InlineAlert>{error}</InlineAlert>
          <Button onClick={() => retry(attempt + 1)}>تلاش دوباره</Button>
        </div>
      ) : (
        trips?.map((trip) => (
          <TripCard
            key={trip.id}
            trip={trip}
            cases={data?.cases.filter((ticket) => ticket.trip === trip.id)}
            openCase={open}
            toggleReport={() =>
              setReportTripId((selected) =>
                selected === trip.id ? "" : trip.id,
              )
            }
          >
            {reportTripId === trip.id && (
              <div className="grid gap-3 mt-5">
                <Field label="نوع وسیله">
                  <Select
                    value={kind}
                    onChange={(e) => setKind(e.target.value as Kind)}
                  >
                    <Options />
                  </Select>
                </Field>
                <Composer
                  scope={[session.user.id, trip.id, kind].join(":")}
                  label="ثبت گزارش و شروع گفتگو"
                  disabled={!data}
                  submit={(text) =>
                    run({ type: "open", trip: trip.id, kind, text })
                  }
                />
              </div>
            )}
          </TripCard>
        ))
      )}
    </section>
  );
}
