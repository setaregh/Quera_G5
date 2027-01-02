import type { PassengerTab } from "@/features/trips/types/passenger-place";

export const tabs: { value: PassengerTab; label: string }[] = [
  { value: "cases", label: "پرونده‌های من" },
  { value: "trips", label: "سفرهای من" },
];
