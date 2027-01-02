import { ArrowLeft } from "lucide-react";
import type { Trip } from "@/features/trips/types/trip";

export function TripRoute({ trip }: { trip: Trip }) {
  return (
    <span className="inline-flex max-w-full flex-wrap items-center gap-x-1.5">
      <bdi>{trip.origin}</bdi>
      <ArrowLeft className="text-primary" size={14} aria-hidden="true" />
      <span className="sr-only">به</span>
      <bdi>{trip.destination}</bdi>
    </span>
  );
}
