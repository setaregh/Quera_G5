import { useLayoutEffect } from "react";

export function AfterMount({ run }: { run: () => void }) {
  useLayoutEffect(run, [run]);
  return null;
}
