import { useIsMutating } from "@tanstack/react-query";

export const useSaving = () => useIsMutating() > 0;
