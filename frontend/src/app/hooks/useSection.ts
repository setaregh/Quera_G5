import { useEffect } from "react";
import { go, useAddress } from "@/lib/address";

export function useSection<Section extends string>(
  sections: readonly Section[],
) {
  const { path } = useAddress();
  const section = sections.find((name) => name === path[0]);
  useEffect(() => {
    if (!section) go("/cases", { replace: true });
  }, [section]);
  return section;
}
