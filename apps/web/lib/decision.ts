export type Readiness = {
  ready: boolean;
  blockers: { key: string; detail: string }[];
  warnings: string[];
  counts: Record<string, number>;
  duplicate_count: number;
};
export type Metrics = {
  skill_gap: number;
  direction_gap: number;
  scale: {
    intake: number;
    expected_graduates: number;
    accessible_openings: number;
    surplus: number;
  };
  skills: {
    direction_id: string;
    skill_id: string;
    skill: string;
    planned_coverage: number;
    gap: number;
    support_hours: number;
    required_hours: number;
  }[];
  directions: {
    direction_id: string;
    direction: string;
    intake: number;
    intake_share: number;
    target_share: number;
    skill_gap: number;
  }[];
};
export type ScenarioRow = {
  scenario: string;
  year: number;
  variant: string;
  employment_rate: number;
  starting_salary: number;
  planned_skill_match: number;
  expected_graduates: number;
};
export type Plan = {
  label: string;
  status: string;
  message?: string;
  identical_to: number | null;
  relative_gap?: number;
  intake?: Record<string, number>;
  metrics?: Metrics;
  changes?: {
    course_id: string;
    before: { hours: number; credits: number };
    after: { hours: number; credits: number };
    source: string;
    reason: string;
  }[];
  audit?: {
    feasible: boolean;
    resources: {
      resource_id: string;
      used: number;
      capacity: number;
      unit: string;
      source: string;
    }[];
  };
  forecast?: {
    rows: ScenarioRow[];
    salary_unit: string;
    first_new_admissions_graduation_year: number;
    interpretation: string;
    backtests: Record<
      string,
      {
        method: string;
        candidates: { method: string; mae: number | null; folds: unknown[] }[];
      }
    >;
  };
};
export type DecisionResult = {
  admission_controller: {
    observed_employment_rate: number;
    observed_year: number;
    reference_rate: number;
    feedback_gain: number;
    multiplier: number;
    rule: string;
  };
  status: string;
  baseline: Metrics;
  baseline_audit: { feasible: boolean; violations: string[] };
  plans: Plan[];
  selected_plan: number | null;
  risks: {
    id: string;
    trigger: string;
    impact: string;
    action: string;
    owner: string;
    evidence: string;
  }[];
  warnings: string[];
  evidence: unknown[];
  method: { evidence_mode: string; causal_effect_identified: boolean };
};
export type DecisionRun = {
  id: string;
  status: string;
  phase: string;
  progress: { done?: number; total?: number };
  stale: boolean;
  error: string | null;
  result: DecisionResult | null;
  created_at: string;
  updated_at: string;
};
export type DecisionState = {
  storage_available: boolean;
  revision: number;
  configuration: Record<string, unknown> | null;
  preflight: Readiness;
  latest: DecisionRun | null;
};
export const DECISION_BASE = "/api/v1/organization/decision";
export async function decisionApi<T>(
  path = "",
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(DECISION_BASE + path, {
    ...init,
    cache: "no-store",
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  const value = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      typeof value?.detail === "string"
        ? value.detail
        : Array.isArray(value?.detail)
          ? value.detail
              .slice(0, 5)
              .map(
                (e: { loc?: (string | number)[]; msg?: string }) =>
                  `${e.loc?.slice(1).join(".") ?? "参数"}：${e.msg ?? "无效"}`,
              )
              .join("；")
          : `请求未完成（${response.status}），请重试。`;
    throw new Error(detail);
  }
  return value as T;
}
