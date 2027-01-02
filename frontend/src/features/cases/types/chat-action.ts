export type ChatAction = { ticket: string } & (
  | { type: "send"; text: string }
  | { type: "stop" | "retry"; message: string }
  | { type: "escalate" }
);

export type RunChatAction = (action: ChatAction) => Promise<boolean>;
