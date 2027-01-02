import type { Kind } from "@/features/cases/types/case";
import type { ChatAction } from "@/features/cases/types/chat-action";

export type OpenCaseAction = {
  type: "open";
  trip: string;
  kind: Kind;
  text: string;
};

export type PassengerAction = OpenCaseAction | ChatAction;

export type RunPassengerAction = (action: PassengerAction) => Promise<boolean>;

export type OpenedCase = { ticket: string; replyFailed: boolean };
