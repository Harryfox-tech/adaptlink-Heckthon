export const RESEARCH_BASE = "/api/v1/organization/research";
export async function researchApi<T>(path = "", options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${RESEARCH_BASE}${path}`, { ...options, cache: "no-store", headers: { ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }), ...options.headers } });
  if (!response.ok) {
    const value = await response.json().catch(() => null);
    throw new Error(typeof value?.detail === "string" ? value.detail : `研究请求未完成（${response.status}），请检查输入后重试。`);
  }
  return response.json() as Promise<T>;
}
export type ResearchScope = { start_year: number; end_year: number; family: number | null; source: "all" | "listed" | "graduate"; bachelor_only: boolean; experience: number | null; market_profile?: string | null; curriculum_source_id?: string | null };
export type SkillFocus = { id: string; label: string };
export type ResearchProgram = { major: string; version: number; minimum_credits: number | null; coded_rows: number; program_type: string; source_id?: string; market_profile_ids?: string[]; structural_adjustments_allowed?: boolean };
export type ResearchDisplayContext = { institution: string; major: string; version?: number; program_type?: string; status?: string; run_id?: string; source_documents?: number; program_count?: number };
export type ResearchMeta = {
  input_origin?: string;
  digest: string; institution: string; major: string; region: string; passages: number; source_documents: number; reference_rows: number; boundaries: string[];
  plans: ResearchProgram[];
  comparison_plans?: ResearchProgram[];
  market_profiles?: { id: string; label: string; majors: string[]; families?: string[] }[];
  program_readiness?: { major: string; status: string; plans: number; missing: string[]; notice: string }[];
  market: { city: string; start_year: number; end_year: number; partial_years: number[]; date_range: string[]; families: string[]; counts: Record<string, number>; rules: Record<string, string> };
};
export type ResearchState = { storage_available: boolean; catalog: ResearchMeta | null; message: string; briefs: { id: string; catalog_digest: string; scope: ResearchScope; created_at: string }[] };
export type Course = { course_id: string; name: string; credits: number; hours: number; theory_hours?: number | null; experiment_hours?: number | null; practice_hours?: number | null; source_id: string; page: number; quote?: string; normalization_note?: string; source_hour_scheme?: string; locator_kind?: string };
export type AdEvidence = { id: string; title: string; company: string; posted_at: string; source_file: string; source_record: number; text: string; omitted_characters: number; excerpts: { skill_id: string; quote: string }[] };
export type DemandMovement = {
  status: "available" | "insufficient_data";
  years: { year: number; count: number }[];
  minimum_per_year: number;
  skills: { id: string; label: string; before: number; after: number; delta_pp: number }[];
  notice: string;
};
export type MarketResult = {
  decision?: SkillDecision;
  demand_movement?: DemandMovement;
  scope: ResearchScope; count: number; curriculum_version: number; interpretation: string; example_count_in_pack: number;
  quality: Record<string, number>; salary_median_interval: { low: number; high: number | null; n: number } | null;
  years: { year: number; count: number; partial: boolean }[];
  skills: { id: string; label: string; count: number; share: number; course_titles: Course[]; comparison_course_titles?: (Course & { major: string; version: number })[] }[]; examples: AdEvidence[];
};
export type SkillDecision = {
  plan: { major: string; version: number; program_type: string; source_id: string | null };
  pairs: { a: string; b: string; count: number; expected: number; lift: number }[];
  forecast: { years: number[]; target_year: number | null; method: "last" | "pooled" | "ridge" | null;
    folds: { year: number; n: number; mae: number; baseline_mae: number; pooled_mae: number; ridge_mae: number }[] };
  course_priorities: { id: string; label: string; predicted: number | null; observed: number; title_count: number; action: string;
    title_example: Pick<Course, "course_id" | "name" | "source_id" | "page"> | null;
    mapped_rows: number; official: { course: string; outcomes: string[]; source_id: string; page: number }[];
    syllabus: { source_id: string; page: number; course_ids: string[]; quote: string }[] }[];
  review_portfolio: { chosen: { id: string; additional: number }[]; covered: number; baseline: string[]; baseline_covered: number;
    folds: { year: number; n: number; chosen: string[]; covered: number; baseline_covered: number }[] };
};
export type Passage = { id: string; source_id: string; filename: string; page: number; kind: string; sha256: string; method: string; text?: string; excerpt?: string; url?: string; offset?: number };
export type ReferenceRow = { metric: string; group: string; cohort: number; value: number; population_level: string; review_status: string; sources: { filename: string; sha256: string; page: number; table: string; quote: string }[] };
export type ReferenceData = { metrics: Record<string, { label: string; unit: string; note: string }>; rows: ReferenceRow[]; interpretation: string };
export type CampusData = {
  institution: string;
  association_matrix?: AssociationMatrix;
  comparison_plans?: { major: string; version: number; program_type?: string; minimum_credits: number; courses: Course[]; source_id: string; source_conflicts?: { page: number; field: string; observation: string }[]; association_matrix?: AssociationMatrix }[];
  plans: { major: string; version: number; source_id?: string; minimum_credits: number | null; courses: Course[]; uncoded_requirements: string }[];
  course_changes: { type: string; fields: string[]; before: Course | null; after: Course | null }[];
  school_outcomes: { cohort: number; major: string; graduates: number; destination_rate: number; employed_share: number; cutoff: string; page_reference: string }[];
  case_analysis: {
    pathways: { id: string; label: string; elective_credits: number; limitation: string; groups: { label: string; credits: number; courses: Course[] }[] }[];
    implementation: { year: number; action: string }[]; risks: { name: string; response: string }[]; remaining: string[];
    income_backtest: { metric: string; population: string; interpretation: string; fit: { candidates: { method: string; mae: number | null; folds: { test_year: number; actual: number; prediction: number; absolute_error: number }[] }[] } };
  };
};
export type AssociationMatrix = { version: number; interpretation: string; rows: { name: string; outcome_ids: number[]; page: number; source_id: string }[]; outcomes: { id: number; label: string; mapped_rows: number }[] };
