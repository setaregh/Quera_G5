const trips = ["trips"] as const;
const cases = ["passenger"] as const;

export const passengerKeys = {
  trips,
  tripCases: (trip: string) => [...trips, trip, "cases"] as const,
  cases,
  list: (page: number) => [...cases, "cases", page] as const,
  chat: (id: string) => [...cases, "chat", id] as const,
};
