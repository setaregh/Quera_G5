export type PassengerTab = "cases" | "trips";

export type PassengerPlace = {
  tab: PassengerTab;
  page: number;
  tripsPage: number;
  expandedTrip: string;
  openCase: string;
  reportTrip: string;
};
