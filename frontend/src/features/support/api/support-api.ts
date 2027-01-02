import {
  CASES_PER_PAGE,
  LAST_OFFSET,
} from "@/features/support/constants/case-list";
import type {
  CaseListPage,
  CaseView,
} from "@/features/support/types/case-list";
import type {
  Person,
  ServerCase,
  ServerCaseDetail,
} from "@/features/support/types/server-case";
import type { StaffCase } from "@/features/support/types/staff-case";
import type { CaseAction } from "@/features/support/types/support-action";
import {
  toListedCase,
  toStaff,
  toStaffCase,
} from "@/features/support/utils/to-staff-case";
import { get, getPage, post } from "@/lib/http/client";

async function requestCases(
  token: string,
  view: CaseView,
  page: number,
): Promise<CaseListPage> {
  const offset = (page - 1) * CASES_PER_PAGE;
  const code = view.code.trim();
  const { rows, total } = await getPage<ServerCase>("support/cases", token, {
    limit: CASES_PER_PAGE + 1,
    offset,
    list: code ? undefined : view.queue,
    tracking_code: code || undefined,
    item_type: view.kind || undefined,
  });
  return {
    page,
    total,
    cases: rows.slice(0, CASES_PER_PAGE).map(toListedCase),
    more:
      rows.length > CASES_PER_PAGE && offset + CASES_PER_PAGE <= LAST_OFFSET,
  };
}

export async function listCases(token: string, view: CaseView) {
  let found = await requestCases(token, view, view.page);
  while (!found.cases.length && found.page > 1) {
    const lastFilled = Math.ceil(found.total / CASES_PER_PAGE);
    const page = Math.max(Math.min(found.page - 1, lastFilled), 1);
    found = await requestCases(token, view, page);
  }
  return found;
}

export async function getCase(token: string, id: string): Promise<StaffCase> {
  return toStaffCase(await get<ServerCaseDetail>(`support/cases/${id}`, token));
}

export async function listOperators(token: string) {
  return (await get<Person[]>("support/operators", token)).map(toStaff);
}

function requestFor(action: CaseAction, id: string): [string, object] {
  switch (action.type) {
    case "accept":
      return ["accept", { client_action_id: id }];
    case "handoff":
      return ["hand-off", { client_action_id: id, to_operator_id: action.to }];
    case "close":
      return ["close", { client_action_id: id, reason: action.text }];
    case "note":
      return ["notes", { client_note_id: id, content: action.text }];
    case "send":
      return ["replies", { client_message_id: id, content: action.text }];
  }
}

export async function changeCase(
  token: string,
  action: CaseAction,
  id: string,
) {
  const [path, body] = requestFor(action, id);
  await post(`support/cases/${action.ticket}/${path}`, token, body);
}
