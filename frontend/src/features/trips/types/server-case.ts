import type { Kind, Message, Ticket } from "@/features/cases/types/case";

export type PassengerCase = {
  id: string;
  version: number;
  tracking_code: string;
  trip_id: string;
  item_type: Kind;
  status: Ticket["status"];
  assigned_operator: { full_name: string } | null;
  created_at: string;
};

export type PassengerChat = PassengerCase & {
  messages: {
    id: string;
    seq: number;
    sender_type: Message["sender"];
    content: string;
    status: Message["status"];
    created_at: string;
  }[];
};
