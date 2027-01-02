import type { Message } from "@/features/cases/types/case";

export const messageStates: Record<Message["status"], string> = {
  complete: "ثبت شد",
  streaming: "در حال نوشتن…",
  failed: "خطا",
  interrupted: "پاسخ ناقص",
};
