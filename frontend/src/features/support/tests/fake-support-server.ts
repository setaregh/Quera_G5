import type {
  Person,
  ServerCaseDetail,
  ServerSummary,
} from "@/features/support/types/server-case";

export const at = "2026-12-01T16:00:00Z";
export const sara: Person = { id: "a", full_name: "Sara" };
export const amir: Person = { id: "b", full_name: "Amir" };

export const serverCase = (
  changes: Partial<ServerCaseDetail> = {},
): ServerCaseDetail => ({
  id: "c",
  version: 1,
  tracking_code: "C-14",
  item_type: "earbuds",
  status: "in_progress",
  assigned_operator: sara,
  updated_at: at,
  trip: {
    id: "t",
    ended_at: at,
    passenger: { id: "p", full_name: "Niloofar" },
    vehicle: {
      plate: "12",
      model: "Peugeot",
      color: "silver",
      driver_name: "Ali",
    },
  },
  messages: [
    {
      id: "m",
      sender_type: "passenger",
      content: "hello",
      status: "complete",
      created_at: at,
    },
  ],
  notes: [{ author: amir, content: "called", created_at: at }],
  reservations: [
    {
      status: "active",
      item: {
        id: "i",
        reports: [
          { tracking_code: "F-71", item_type: "earbuds" },
          { tracking_code: "F-82", item_type: "earbuds" },
        ],
      },
    },
  ],
  events: [
    {
      event_type: "handed_off",
      actor: amir,
      to_operator: sara,
      reason: null,
      created_at: at,
    },
  ],
  ...changes,
});

export const serverSummary = (
  changes: Partial<ServerSummary> = {},
): ServerSummary => ({
  id: "s1",
  status: "draft",
  is_outdated: false,
  item_details: "black case",
  open_points: null,
  next_question: "any mark?",
  reviewed_by: null,
  reviewed_at: null,
  last_approved: null,
  ...changes,
});

const isPost = (init?: RequestInit) => init?.method === "POST";

export function fakeSupportServer(cases = [serverCase()]) {
  const state = {
    cases,
    summary: null as ServerSummary | null,
    asked: [] as string[],
  };

  function list(query: URLSearchParams) {
    const code = query.get("tracking_code")?.toUpperCase();
    const queue = query.get("list");
    const offset = Number(query.get("offset"));
    const found = state.cases.filter((c) => {
      if (code) return c.tracking_code === code;
      if (queue !== "mine") return c.status === queue;
      return c.status === "in_progress" && c.assigned_operator?.id === sara.id;
    });
    return Response.json(
      found.slice(offset, offset + Number(query.get("limit"))),
      { headers: { "X-Total-Count": String(found.length) } },
    );
  }

  function answer(path: string, init?: RequestInit): Response | undefined {
    if (!path.startsWith("/api/v1/support/")) return;
    state.asked.push(path.replace("/api/v1/support/", ""));
    if (path.endsWith("/operators")) return Response.json([sara, amir]);
    const [route, query] = path.split("?");
    if (query) return list(new URLSearchParams(query));
    if (route.endsWith("/summary")) return Response.json(state.summary);
    if (isPost(init)) return Response.json(state.summary ?? {});
    const found = state.cases.find(({ id }) => route.endsWith(`/cases/${id}`));
    return found
      ? Response.json(found)
      : Response.json({ error: {} }, { status: 404 });
  }

  return { state, answer };
}
