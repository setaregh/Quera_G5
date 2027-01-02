import { addressOf, pageIn, type Address } from "../../shared/address";

export type PassengerTab = "cases" | "trips";
export type PassengerPlace = {
  tab: PassengerTab;
  page: number;
  tripsPage: number;
  expandedTrip: string;
  openCase: string;
  reportTrip: string;
};

export function placeOf({ path, query }: Address): PassengerPlace {
  const [section, id = "", part] = path;
  const inTrips = section === "trips";
  return {
    tab: inTrips || query.get("tab") === "trips" ? "trips" : "cases",
    page: pageIn(query),
    tripsPage: pageIn(query, "trips_page"),
    expandedTrip: query.get("trip") ?? "",
    openCase: inTrips ? "" : id,
    reportTrip: inTrips && part === "report" ? id : "",
  };
}

function pathOf({ tab, openCase, reportTrip }: PassengerPlace) {
  if (openCase) return `/cases/${openCase}`;
  if (reportTrip) return `/trips/${reportTrip}/report`;
  return `/${tab}`;
}

export const placeHref = (place: PassengerPlace) =>
  addressOf(pathOf(place), {
    tab: place.openCase && place.tab === "trips" ? "trips" : undefined,
    page: place.page > 1 ? place.page : undefined,
    trips_page: place.tripsPage > 1 ? place.tripsPage : undefined,
    trip: place.expandedTrip,
  });
