export type OrganizationRole = "school" | "enterprise";
export type DatasetKind = "jobs" | "curriculum" | "employment" | "enrollment" | "policy" | "resources";
export type StageId = "demand" | "gap" | "design" | "verify" | "action";
export type AnalysisScope = { organization: string; major: string; region: string; industry: string; period: string; curriculum_version: string; objective: string };
export type AnalysisConstraints = { credit_limit: number | null; enrollment_change_limit: number | null; faculty: string; prerequisites: string; resources: string; direction_rules: string };
export type DatasetSchema = { kind: DatasetKind; label: string; description: string; required_fields: string[]; optional_fields: string[]; field_labels: Record<string, string> };
export type DatasetSummary = { id: string; kind: DatasetKind; label: string; filename: string; source_name: string; source_url: string; row_count: number; sha256: string; imported_at: string; scope_matches: boolean };
export type ReadinessCheck = { key: string; label: string; status: "ready" | "missing" | "needs_review" | "warning" | "conflict"; detail: string };
export type AdaptationState = {
  owner_id: string; role: OrganizationRole; revision: number; scope: AnalysisScope; constraints: AnalysisConstraints;
  datasets: DatasetSummary[]; checks: ReadinessCheck[];
  stages: { id: StageId; label: string; status: "needs_scope" | "needs_data" | "inputs_ready" | "action_available"; required_datasets: DatasetKind[]; missing_labels: string[] }[];
  events: { id: string; action: string; detail: string; created_at: string }[];
  updated_at: string | null; checked_at: string | null; storage_status: "available" | "new" | "unavailable"; storage_message: string; analysis_status: "not_started";
};
export const EMPTY_SCOPE: AnalysisScope = { organization: "", major: "", region: "", industry: "", period: "", curriculum_version: "", objective: "" };
export const EMPTY_CONSTRAINTS: AnalysisConstraints = { credit_limit: null, enrollment_change_limit: null, faculty: "", prerequisites: "", resources: "", direction_rules: "" };
export const DATASET_LABELS: Record<DatasetKind, string> = { jobs: "岗位需求", curriculum: "课程与大纲", employment: "专业就业汇总", enrollment: "招生与毕业规模", policy: "政策与产业资料", resources: "师资与资源" };
export const PROCESS_STAGES: { id: StageId; title: string; subtitle: string; purpose: string; output: string; next: string; kinds: DatasetKind[] }[] = [
  { id: "demand", title: "需求梳理", subtitle: "企业需要什么", purpose: "整理真实岗位的任务、技能要求和适用情境，建立双方可以理解的需求口径。", output: "带原文依据的岗位能力要求", next: "先确定分析范围，再整理岗位资料。", kinds: ["jobs", "policy"] },
  { id: "gap", title: "培养差距", subtitle: "课程支持到哪里", purpose: "把具体岗位要求对应到课程目标与考核内容，区分直接支持、部分支持和证据不足。", output: "技能结构、培养方向与规模的差距依据", next: "准备课程目标或大纲，课程名称本身不足以判断覆盖。", kinds: ["jobs", "curriculum"] },
  { id: "design", title: "调整方案", subtitle: "怎样调整才可行", purpose: "围绕课程与学时、方向分流和招生规模设计方案，同时检查师资、先修关系及资源边界。", output: "有资源边界和版本记录的调整方案", next: "登记课程、方向与资源边界，在“分析与方案”中求解并复核。", kinds: ["curriculum", "enrollment", "resources"] },
  { id: "verify", title: "效果复核", subtitle: "依据是否站得住", purpose: "对照保持现状与调整方案，在明确假设下比较不同情景。四年就业推演需要真实历史口径与参数。", output: "可复核的对照、情景、假设与风险", next: "先补齐真实就业汇总与届别人数，在“分析与方案”中运行同条件对照。", kinds: ["employment", "enrollment"] },
  { id: "action", title: "协同落实", subtitle: "让下一步发生", purpose: "把已确认的需求连接到岗位、实践项目与合作行动，保留操作回执，持续积累真实反馈。", output: "实际业务记录与后续复核入口", next: "现有岗位和项目流程可直接使用，不必等待全部分析资料。", kinds: [] },
];

const BASE = "/api/v1/organization/adaptation";
async function api<T>(path = "", init?: RequestInit): Promise<T> {
  const response = await fetch(BASE + path, { ...init, cache: "no-store", headers: { ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }), ...init?.headers } });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = typeof body?.detail === "string" ? body.detail : Array.isArray(body?.detail) ? "填写内容或资料格式不符合要求，请检查后重试。" : `请求未完成（${response.status}），请稍后重试。`;
    throw new Error(detail);
  }
  return body as T;
}
export function loadAdaptation(signal?: AbortSignal) { return api<AdaptationState>("", { signal }); }
export function loadDatasetSchemas(signal?: AbortSignal) { return api<DatasetSchema[]>("/schemas", { signal }); }
export function saveAdaptation(revision: number, scope: AnalysisScope, constraints: AnalysisConstraints) { return api<AdaptationState>("", { method: "PUT", body: JSON.stringify({ revision, scope, constraints }) }); }
export function checkAdaptation(revision: number) { return api<AdaptationState>("/check", { method: "POST", body: JSON.stringify({ revision }) }); }
export function uploadAdaptation(revision: number, kind: DatasetKind, file: File, sourceName: string, sourceUrl: string) {
  const form = new FormData(); form.set("revision", String(revision)); form.set("kind", kind); form.set("file", file); form.set("source_name", sourceName); form.set("source_url", sourceUrl);
  return api<AdaptationState>("/datasets", { method: "POST", body: form });
}
export function removeAdaptationDataset(revision: number, id: string) { return api<AdaptationState>(`/datasets/${encodeURIComponent(id)}`, { method: "DELETE", body: JSON.stringify({ revision }) }); }
export function templateHref(kind: DatasetKind) { return `${BASE}/templates/${kind}`; }
export function downloadPreparation(state: AdaptationState | null, scope: AnalysisScope, constraints: AnalysisConstraints, dirty: boolean) {
  const body = { document_type: "adaptation_preparation", exported_at: new Date().toISOString(), notice: "准备记录，不含尚未执行的能力评分或就业预测。", unsaved_draft: dirty || !state?.revision, scope, constraints, saved_revision: state?.revision ?? null, datasets: state?.datasets ?? [], checks: dirty ? [] : state?.checks ?? [], events: state?.events ?? [] };
  const url = URL.createObjectURL(new Blob([JSON.stringify(body, null, 2)], { type: "application/json;charset=utf-8" }));
  const link = document.createElement("a"); link.href = url; link.download = "AdaptLink-分析准备记录.json"; document.body.appendChild(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function parseLocalDraft(raw: string | null): { scope: AnalysisScope; constraints: AnalysisConstraints; savedAt: string } | null {
  if (!raw) return null;
  try {
    const value = JSON.parse(raw);
    if (!value || !value.scope || !value.constraints || typeof value.savedAt !== "string") return null;
    const scope = { ...EMPTY_SCOPE };
    for (const key of Object.keys(scope) as (keyof AnalysisScope)[]) { if (typeof value.scope[key] !== "string") return null; scope[key] = value.scope[key]; }
    const constraints = { ...EMPTY_CONSTRAINTS };
    for (const key of ["faculty", "prerequisites", "resources", "direction_rules"] as const) { if (typeof value.constraints[key] !== "string") return null; constraints[key] = value.constraints[key]; }
    for (const key of ["credit_limit", "enrollment_change_limit"] as const) { const number = value.constraints[key]; if (number !== null && (typeof number !== "number" || !Number.isFinite(number))) return null; constraints[key] = number; }
    return { scope, constraints, savedAt: value.savedAt };
  } catch { return null; }
}
