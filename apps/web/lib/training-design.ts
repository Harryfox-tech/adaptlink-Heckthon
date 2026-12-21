export const trainingAbilities = [
  { id: "C-REASON", label: "信息分析", note: "区分事实与假设，检验自己的判断" },
  { id: "C-EVIDENCE", label: "证据核验", note: "把声明连接到可追溯的材料" },
  { id: "C-PLAN", label: "行动规划", note: "安排步骤、资源与备选方案" },
  { id: "C-COMM", label: "表达说服", note: "向具体对象说明观点、回应异议" },
  { id: "C-COLLAB", label: "协作协调", note: "协商分工，处理交接与卡点" },
  { id: "C-REFLECT", label: "学习复盘", note: "依据结果调整方法，检验迁移" },
] as const;
export type FocusId = typeof trainingAbilities[number]["id"];
export type CustomTrainingSpec = {
  title: string; brief: string; material: string; constraints: string; audience: string;
  focus: FocusId[]; format: "case" | "dialogue" | "plan";
  difficulty: "foundation" | "applied" | "stretch"; action_limit: 4 | 6 | 8;
};
export const defaultTraining: CustomTrainingSpec = {
  title: "我的定制训练", brief: "", material: "", constraints: "", audience: "",
  focus: ["C-REASON", "C-PLAN"], format: "case", difficulty: "applied", action_limit: 6,
};
export type LearningReport = {
  session_id: string; report_id: string; title: string; scenario_id: string; url: string; created_at: string;
  goal?: string; custom_training?: CustomTrainingSpec | null;
  limits: string; next_steps: string[];
  criteria: {criterion_id: string; label: string; independent_level: number | null; assisted_level: number | null; status?: string}[];
  observations: {id: string; criterion_id: string; observation: string; level: number | null; eligibility: string; review_required?: boolean; limits?: string; evidence_refs?: {quote: string; filename?: string}[]}[];
};
import type {GrowthTrack} from "./growth";
export type LearningContext = {
  growth?: {tracks: GrowthTrack[]};
  reports: LearningReport[]; ongoing: {session_id: string; title: string; url: string; status: string}[];
  next_task: {title: string; reason: string; url: string; source_url?: string}; limits?: string;
};
export function trainingHref(label: string, focus?: string) {
  const params = new URLSearchParams({scenario: "custom-challenge", mode: "training", goal: `练习${label}`});
  if (focus && trainingAbilities.some(item => item.id === focus)) params.set("focus", focus);
  return "/student/simulators/lab?" + params.toString();
}
