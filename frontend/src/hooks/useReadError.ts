import { useState } from "react";
import { errorText } from "@/lib/http/http-error";

type Read = { error: unknown; errorUpdatedAt: number; dataUpdatedAt: number };

export function useReadError(...reads: Read[]) {
  const [last, keep] = useState<unknown>();
  const error = reads.find((read) => read.error)?.error;
  if (error && error !== last) keep(error);
  const failed = reads.some((read) => read.errorUpdatedAt > read.dataUpdatedAt);
  return failed ? errorText(error ?? last) : "";
}
