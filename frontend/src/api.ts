export type Overview = {
  org_name: string;
  as_of: string;
  year: number;
  case_count: number;
  types: Record<string, number>;
  entities: Record<string, number>;
  stages: Record<string, number>;
  statuses: Record<string, number>;
  trend: { year: number; count: number }[];
  forecast_wan: number;
  occurred_wan: number;
  pending_wan: number;
  budget_wan: number;
  remain_wan: number;
  cash_remain_wan: number;
  execution: number | null;
  apply_official_wan: number;
  apply_agency_wan: number;
  maint_official_wan: number;
  maint_service_wan: number;
  saved_wan: number;
  in_review: number;
  grant_pending: number;
  maintain: number;
  maintain_stop: number;
  abandon: number;
  expired: number;
  draft: number;
  next_due_wan: number;
  next_due_count: number;
  apply_quarters: { quarter: number; actual: number; plan: number; forecast: number; official: number; agency: number; actual_official: number; actual_agency: number }[];
  maintain_quarters: { quarter: number; occurred: number; pending: number; official: number; regular: number; grant: number; service: number; count: number }[];
  grant_q4_count: number;
  grant_q4_wan: number;
  next_q1_count: number;
  next_q1_wan: number;
  apply_actual_count: number;
  apply_plan_count: number;
  apply_actual_official_wan: number;
  apply_actual_agency_wan: number;
  apply_actual_saved_wan: number;
  maint_occurred_official_wan: number;
  maint_pending_official_wan: number;
  maint_regular_wan: number;
  maint_grant_wan: number;
  annuity_bands: { band: string; inv: number; um: number; des: number; official_wan: number }[];
  quarters: number[];
  by_entity: {
    id: string;
    name: string;
    short: string;
    locked: boolean;
    reduction: string;
    cases: number;
    inv: number;
    um: number;
    des: number;
    fee_app: number;
    fee_maint: number;
    forecast: number;
    budget: string;
  }[];
  fees: Record<string, number>;
};

export type CaseRow = {
  case_no: string;
  app_no: string | null;
  patent_type: string;
  status: string;
  stage: string;
  entity: string;
  reduction_rule: string;
  filing_date: string | null;
  current_year: number;
  next_due: string;
  next_amount: number;
  quarter: string;
  timeline?: { year: number; due: string; official: number; kind: string; occurred: boolean; patent_year: number }[];
};

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res.json() as Promise<T>;
}

export function fetchOverview(entity: string, year: string, quarters: number[]) {
  const params = new URLSearchParams({ year, quarters: quarters.join(",") });
  if (entity !== "全部主体") params.set("entity", entity);
  return json<Overview>(`/api/v1/overview?${params}`);
}

export function fetchCases(params: Record<string, string>) {
  return json<{ items: CaseRow[]; count: number }>(`/api/v1/cases?${new URLSearchParams(params)}`);
}

export function fetchCase(caseNo: string) {
  return json<CaseRow>(`/api/v1/cases/${encodeURIComponent(caseNo)}`);
}

export function exportUrl(slice: string, year: string, entity: string) {
  const params = new URLSearchParams({ slice, year });
  if (entity !== "全部主体") params.set("entity", entity);
  return `/api/v1/cases/export?${params}`;
}

export function fetchAlloc() {
  return json<any>("/api/v1/alloc");
}

export function saveAlloc(body: unknown) {
  return json("/api/v1/alloc", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

export function addEntity(body: { name: string; short: string; reduction: string }) {
  return json("/api/v1/entities", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

export function deleteEntity(id: string) {
  return json(`/api/v1/entities/${id}`, { method: "DELETE" });
}

export function saveRules(body: unknown) {
  return json("/api/v1/rules", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
}

export function fetchImports() {
  return json<{ items: any[] }>("/api/v1/imports");
}

export function fetchMapping() {
  return json<Record<string, unknown>>("/api/v1/mapping");
}

export async function uploadBills(file: File) {
  const data = new FormData();
  data.append("file", file);
  return json("/api/v1/imports/bills", { method: "POST", body: data });
}

export function fetchBills() {
  return json<{ items: any[] }>("/api/v1/bills");
}

export async function uploadLedger(file: File) {
  const data = new FormData();
  data.append("file", file);
  return json("/api/v1/imports/ledger", { method: "POST", body: data });
}
