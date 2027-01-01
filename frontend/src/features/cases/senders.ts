import { Bot, UserRound, type LucideIcon } from "lucide-react";
import type { Message } from "../../shared/workflow";
import { SupporterIcon } from "./SupporterIcon";

type Sender = { name: string; Icon?: LucideIcon; bubble: string; icon: string };

export const senders: Record<Message["sender"], Sender> = {
  passenger: {
    name: "مسافر",
    Icon: UserRound,
    bubble: "bg-info-bg",
    icon: "text-info-text",
  },
  assistant: {
    name: "دستیار هوشمند",
    Icon: Bot,
    bubble: "bg-assistant-bg",
    icon: "text-assistant-text",
  },
  operator: {
    name: "کارشناس",
    Icon: SupporterIcon,
    bubble: "bg-message-own",
    icon: "text-primary",
  },
  system: { name: "سامانه", bubble: "bg-neutral-bg", icon: "text-muted" },
};
