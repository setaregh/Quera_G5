import { useState } from "react";
import { Check } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { formatTime } from "@/lib/format-time";
import { kindNames } from "@/features/cases/constants/kinds";
import type { RunInventoryAction } from "@/features/inventory/types/item-action";
import { CaseStatusBadge } from "@/features/cases/components/CaseStatusBadge";
import { codesOf, vehicleName } from "@/features/inventory/utils/item-names";
import type { FoundItem, Match } from "@/features/inventory/types/item";
import { ReserveDialog } from "./ReserveDialog";

export function MatchCard({
  match,
  item,
  userId,
  run,
  error,
  openCase,
}: {
  match: Match;
  item: FoundItem;
  userId: string;
  run: RunInventoryAction;
  error: string;
  openCase: (id: string) => void;
}) {
  const [reserving, reserve] = useState(false);
  const mine = match.status === "in_progress" && match.owner?.id === userId;
  const reasons = {
    same_vehicle: "همان ماشین",
    same_type: "همان نوع وسیله",
    same_day: "نزدیک به زمان سفر",
    shared_words: `کلمهٔ مشترک: ${match.words.join("، ")}`,
  };
  const blocked =
    match.status === "in_progress"
      ? `مسئول این پرونده ${match.owner?.name} است.`
      : "برای رزرو، اول پرونده را باز کنید و بپذیرید.";
  return (
    <li className="grid gap-3 rounded-control border border-line p-4 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-medium">
          <bdi>{match.code}</bdi> · {kindNames[match.kind]} ·{" "}
          <bdi>{match.passenger}</bdi>
        </h3>
        <CaseStatusBadge size="sm" status={match.status} />
      </div>
      <p
        className="rounded-control bg-canvas px-3 py-2 wrap-anywhere whitespace-pre-wrap"
        dir="auto"
      >
        {match.description}
      </p>
      {match.last.text !== match.description && (
        <div>
          <span className="text-muted">آخرین پیام مسافر:</span>
          <p className="wrap-anywhere whitespace-pre-wrap" dir="auto">
            {match.last.text}
          </p>
        </div>
      )}
      <p className="text-muted">
        {vehicleName(match.vehicle)} · <bdi>{match.vehicle.plate}</bdi> · پایان
        سفر <time dateTime={match.ended}>{formatTime(match.ended)}</time>
      </p>
      <ul
        className="flex flex-wrap gap-1.5"
        role="list"
        aria-label="دلیل شباهت"
      >
        {match.reasons.map((reason) => (
          <li key={reason}>
            <Badge size="sm" variant="info">
              <Check className="me-1" size={12} aria-hidden="true" />
              {reasons[reason]}
            </Badge>
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-2">
        {item.status === "free" && mine && (
          <Button aria-haspopup="dialog" onClick={() => reserve(true)}>
            رزرو برای این پرونده
          </Button>
        )}
        <Button variant="outline" onClick={() => openCase(match.id)}>
          مشاهدهٔ پرونده
        </Button>
        {item.status === "free" && !mine && (
          <span className="text-muted">{blocked}</span>
        )}
      </div>
      {reserving && (
        <ReserveDialog
          match={match}
          item={item.id}
          codes={codesOf(item)}
          run={run}
          error={error}
          onClose={() => reserve(false)}
        />
      )}
    </li>
  );
}
