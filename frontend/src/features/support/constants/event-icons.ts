import {
  Archive,
  ArrowLeftRight,
  Bookmark,
  BookmarkX,
  Headset,
  PackageCheck,
  UserCheck,
  type LucideIcon,
} from "lucide-react";
import type { EventType } from "@/features/support/types/staff-case";

export const eventIcons: Record<EventType, LucideIcon> = {
  operator_requested: Headset,
  accepted: UserCheck,
  handed_off: ArrowLeftRight,
  reserved: Bookmark,
  reservation_cancelled: BookmarkX,
  delivered: PackageCheck,
  closed: Archive,
};
