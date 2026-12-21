"use client";

import { useEffect, useId, useRef, useState } from "react";
import { ArrowDownToLine, Play, RefreshCw } from "lucide-react";
import { RESEARCH_BASE, researchApi, type ResearchMeta, type ResearchScope, type CampusData, type Course, type Passage } from "@/lib/research";
import { SidePanel } from "./workspace-controls";
import { WorkspaceNotice } from "./workspace-feedback";
import "./planning-workbench.css";
import type { ResearchDisplayContext, SkillFocus } from "@/lib/research";

type Request = { major: string; version: number; source_id?: string; market_profile?: string; goal: string; decision_year: number; max_iterations: number; max_lab_conversion: number; skill_focus?: string[]; include_demand_movement?: boolean; policy_evidence?: { passage_id: string; offset: number }[] };
type Candidate = {
  title: string; summary: string;
  findings: { dimension: string; finding: string; limitation: string; evidence_ids: string[] }[];
  courses: { course_id: string; theory_hours: number | null; experiment_hours: number | null; practice_hours: number | null; rationale: string; assessment: string; evidence_ids: string[]; modules: { name: string; hours: number; hours_type?: string; skill_ids: string[] }[] }[];
  directions: { name: string; course_ids: string[]; family_ids: number[]; entry_rule: string; capacity_condition: string; transfer_rule: string }[];
  admissions: { metric_definition: string; trigger: string; observation_years: number; change_limit_percent: number; resource_gate: string; rollback: string };
  validation: { metric: string; method: string; baseline: string; uncertainty: string }[];
  risks: { name: string; course_ids: string[]; consequence: string; warning: string; owner: string; response: string }[];
  assumptions: string[];
  source_support?: { target: string; evidence_id: string; quote: string; interpretation: string; statement: string; limitation: string }[];
};
type ImplementationValidation = { version: number; unit: string; policy: string; interpretation: string; rows: { major: string; route: string; scenario: string; additional_experiment_hours_required: number; theory_hour_delta: number; practical_hour_delta: number; practical_hours_delivered: number; undelivered_hours_if_no_recovery: number; delivered_hours_if_no_recovery: number; scheduled_hours: number }[] };
type RouteComparison = { rows: { major: string; route: string; label: string; after: Record<string, number>; extra_experiment_hours_if_all_offered_once: number }[]; resource_stress: { route: string; additional_experiment_hours_available: number; hour_budget_feasible: boolean }[]; resource_grid_origin: string; interpretation: string; implementation_validation?: ImplementationValidation };
type Review = { route_comparison?: RouteComparison | null; valid: boolean; errors: string[]; not_verified?: string[]; enrollment_feedback?: { metric: string; ready: boolean; triggered: boolean; observations: { cohort: number; value: number }[]; required_feedback_cohorts: number[]; conditional_suggested_change_percent: number; actual_change_percent: number; first_new_intake_graduation_year: number; notice: string }; comparison: null | { population: string; baseline: Record<string, number | null>; proposal: Record<string, number | null>; experiment_practice_delta: number | null; credits_delta: number } };
type QualityReview = { valid: boolean; errors: string[]; summary?: string; blocking_issue_count: number; notice?: string; checks: { criterion: string; verdict: string; severity: string; explanation: string; evidence_ids: string[]; quote: string; suggestion: string }[] };
type Iteration = { iteration: number; candidate: Candidate; review: Review; quality_review?: { assessment: unknown; review: QualityReview } };
type Job = { id: string; catalog_digest: string; institution: string; region: string; program_type?: string; input_coverage?: { course_count: number; unresolved_rows: number; notice: string } | null; policy_sources?: Pick<Passage, "id" | "filename" | "page" | "method">[]; has_demand_movement?: boolean; family_labels: string[]; status: string; phase: string; request: Request; scope: ResearchScope; progress: { done: number; total: number }; iterations: Iteration[]; error: string | null; created_at: string; result: null | { selected_iteration: number | null; selection_rule: string } };
type JobSummary = Omit<Job, "iterations" | "result"> & { iteration_count: number };
type Evidence = { id: string; kind: string; name?: string; filename?: string; page?: number; source_id?: string; sha256?: string; method?: string; quote?: string; facts?: unknown; records?: unknown; notice?: string };
const statusLabels: Record<string, string> = { queued: "等待执行", running: "正在分析", failed: "未完成", interrupted: "运行中断", review_required: "方案待复核", needs_revision: "需要修订" };
const learningLabels: Record<string, string> = { theory: "理论", experiment: "实验", practice: "实践", unallocated: "内容安排，教学形式待确认" };
const dimensionLabels: Record<string, string> = { skills: "技能结构", directions: "培养方向", scale: "规模匹配" };
const qualityLabels: Record<string, string> = { scope: "范围与适用对象", factual_support: "事实与原文支持", curriculum_design: "课程设计与必要性", alternatives: "候选比较与取舍", validation: "验证能否支持结论", admissions_risk: "招生时滞与实施风险" };
function displayIssue(value: string) {
  const fields: Record<string, string> = { source_support: "原文支持", quote: "引文", courses: "课程调整", findings: "差距诊断", evidence_ids: "引用", modules: "教学模块", risks: "风险", directions: "培养方向" };
  return value.replace(/\b(source_support|quote|courses|findings|evidence_ids|modules|risks|directions)\b/g, v => fields[v]).replace(/String should have at most (\d+) characters/g, "字数不能超过$1字").replace(/String should have at least (\d+) characters/g, "至少填写$1字").replace(/List should have at most (\d+) items after validation, not \d+/g, "最多$1项，请减少条目").replace(/Extra inputs are not permitted/g, "包含不支持的字段，请按方案格式修订").replace(/Field required/g, "缺少此项，请补充后修订");
}
const programKey = (p: { major: string; version: number; source_id?: string }) => p.source_id ?? `${p.major}:${p.version}`;

export function PlanningWorkbench({ meta, scope, skillFocus = [], policyEvidence, onPolicySearch, onRemovePolicy, visible, onContextChange }: {
  meta: ResearchMeta;
  scope: ResearchScope;
  skillFocus?: SkillFocus[];
  policyEvidence: Passage[];
  onPolicySearch: () => void;
  onRemovePolicy: (item: Passage) => void;
  visible: boolean;
  onContextChange?: (value: ResearchDisplayContext) => void;
}) {
  const id = useId();
  const plans = [...meta.plans, ...(meta.comparison_plans ?? [])];
  const initial = plans.find(p => scope.curriculum_source_id && p.source_id === scope.curriculum_source_id) ?? meta.plans.reduce((latest, p) => p.version > latest.version ? p : latest, meta.plans[0]);
  const initialProgram = programKey(initial);
  const [program, setProgram] = useState(initialProgram);
  const [goal, setGoal] = useState("保留共同理论基础，基于真实需求比较课程内容与实践结构调整，提出可执行的分流、招生反馈、验证与风险方案。");
  const [useSkillFocus, setUseSkillFocus] = useState(true);
  const [year, setYear] = useState(new Date().getFullYear());
  const [iterations, setIterations] = useState(2);
  const [conversion, setConversion] = useState(initial.structural_adjustments_allowed === false ? 0 : 0.5);
  const [history, setHistory] = useState<JobSummary[]>([]);
  const [job, setJob] = useState<Job | null>(null);
  const [active, setActive] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [sourceCourses, setSourceCourses] = useState<Record<string, Course>>({});
  const key = useRef({ signature: "", value: "" });
  const alive = useRef(true);
  const running = job?.status === "queued" || job?.status === "running";
  const selectedPlan = plans.find(p => programKey(p) === program) ?? plans[0];
  const eligibleProfiles = selectedPlan.market_profile_ids ?? ["digital"];
  const marketProfile = scope.market_profile && eligibleProfiles.includes(scope.market_profile)
    ? scope.market_profile : eligibleProfiles[0] ?? "digital";
  const profileLabel = meta.market_profiles?.find(p => p.id === marketProfile)?.label ?? "软件与数字技术岗位专项";
  const profileFamilies = meta.market_profiles?.find(p => p.id === marketProfile)?.families ?? meta.market.families;
  const taskScope = { ...scope, curriculum_source_id: selectedPlan.source_id ?? null, market_profile: marketProfile, family: marketProfile === (scope.market_profile ?? "digital") ? scope.family : null };
  const focus = marketProfile === (scope.market_profile ?? "digital") ? skillFocus : [];
  const entry = job?.iterations[active];
  const candidate = entry?.review.comparison ? entry.candidate : null;
  useEffect(() => { setProgram(initialProgram); }, [initialProgram]);
  useEffect(() => { if (selectedPlan.structural_adjustments_allowed === false) setConversion(0); }, [selectedPlan]);
  useEffect(() => {
    if (!visible) return;
    const actual = job ? plans.find(p => p.major === job.request.major && p.version === job.request.version && (!job.request.source_id || p.source_id === job.request.source_id)) : selectedPlan;
    const historical = job && job.catalog_digest !== meta.digest;
    onContextChange?.({ institution: job?.institution ?? meta.institution, major: job?.request.major ?? selectedPlan.major, version: job?.request.version ?? selectedPlan.version, program_type: actual?.program_type ?? job?.program_type, status: job?.status, run_id: job?.id, source_documents: historical ? undefined : meta.source_documents, program_count: historical ? undefined : plans.length });
  }, [visible, onContextChange, job?.id, job?.status, selectedPlan, meta]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    alive.current = true;
    const controller = new AbortController();
    void researchApi<{ items: JobSummary[] }>("/planning/runs", { signal: controller.signal }).then(async data => {
      if (controller.signal.aborted) return;
      setHistory(data.items);
      const linked = new URL(window.location.href).searchParams.get("run");
      const latest = linked ?? data.items.find(j => j.catalog_digest === meta.digest)?.id;
      if (latest) { const value = await researchApi<Job>(`/planning/runs/${encodeURIComponent(latest)}`, { signal: controller.signal }); if (!controller.signal.aborted) setJob(value); }
    }).catch(e => { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "任务读取失败，请重新读取。"); });
    return () => { alive.current = false; controller.abort(); };
  }, [meta.digest]);

  useEffect(() => { if (job) setActive(Math.max(0, (job.result?.selected_iteration ?? job.iterations.length) - 1)); }, [job?.id, job?.iterations.length, job?.result?.selected_iteration]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    setSourceCourses({});
    if (!job) return;
    const controller = new AbortController();
    void researchApi<CampusData>(`/${job.catalog_digest}/campus`, { signal: controller.signal }).then(data => {
      const plan = [...data.plans, ...(data.comparison_plans ?? [])].find(p => p.major === job.request.major && p.version === job.request.version && (!job.request.source_id || p.source_id === job.request.source_id));
      if (!controller.signal.aborted && plan) setSourceCourses(Object.fromEntries(plan.courses.map(c => [c.course_id, c])));
    }).catch(() => { /* The saved task and source buttons remain available. */ });
    return () => controller.abort();
  }, [job?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!job || !running) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const value = await researchApi<Job>(`/planning/runs/${encodeURIComponent(job.id)}`, { signal: controller.signal });
        if (controller.signal.aborted) return;
        setJob(value);
        if (value.status === "queued" || value.status === "running") timer = setTimeout(poll, 3500);
      } catch (e) { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "进度读取失败；任务可能仍在运行，请重新读取。"); }
    };
    timer = setTimeout(poll, 1500);
    return () => { controller.abort(); clearTimeout(timer); };
  }, [job?.id, running]); // eslint-disable-line react-hooks/exhaustive-deps

  async function action(task: () => Promise<void>) {
    setBusy(true); setError("");
    try { await task(); } catch (e) { if (alive.current) setError(e instanceof Error ? e.message : "操作未完成，输入已保留。"); }
    finally { if (alive.current) setBusy(false); }
  }
  async function load(runId: string) { const next = await researchApi<Job>(`/planning/runs/${encodeURIComponent(runId)}`); if (alive.current) { setJob(next); setEvidence(null); } }
  async function start() {
    const request: Request = { major: selectedPlan.major, version: selectedPlan.version, source_id: selectedPlan.source_id, market_profile: marketProfile, goal, decision_year: year, max_iterations: iterations, max_lab_conversion: conversion,
      include_demand_movement: true,
      policy_evidence: policyEvidence.map((passage) => ({ passage_id: passage.id, offset: passage.offset ?? 0 })),
      ...(useSkillFocus && focus.length ? { skill_focus: focus.map(s => s.id) } : {}) };
    const payload = { digest: meta.digest, scope: taskScope, request };
    const signature = JSON.stringify(payload);
    if (key.current.signature !== signature || (job && ["review_required", "needs_revision"].includes(job.status))) key.current = { signature, value: crypto.randomUUID() };
    const value = await researchApi<Job>("/planning/runs", { method: "POST", body: JSON.stringify({ ...payload, request_key: key.current.value }) });
    if (!alive.current) return;
    setJob(value); setEvidence(null);
    const latest = await researchApi<{ items: JobSummary[] }>("/planning/runs");
    if (alive.current) setHistory(latest.items);
  }
  async function openEvidence(evidenceId: string) {
    if (!job) return;
    const value = await researchApi<Evidence>(`/planning/runs/${encodeURIComponent(job.id)}/evidence/${encodeURIComponent(evidenceId)}`);
    if (alive.current) setEvidence(value);
  }
  const references = (ids: string[]) => <div className="planning-references">{ids.map(value => <button type="button" key={value} disabled={busy} onClick={() => void action(() => openEvidence(value))}>{value.startsWith("course:") ? `原课 ${value.slice(7)}` : value === "market" ? "需求统计" : value === "school_outcomes" ? "学校去向原值" : "查看原文依据"}</button>)}</div>;

  return <div className="planning-workbench">
    <div className="planning-heading"><div><h4>从真实资料生成调整方案</h4><p className="research-note">选择专业与约束，查看每轮候选、检查问题和修订结果。生成内容须复核，学时检查通过不代表改革效果已证实。</p></div><button type="button" disabled={busy} onClick={() => void action(async () => { const data = await researchApi<{ items: JobSummary[] }>("/planning/runs"); if (alive.current) setHistory(data.items); if (job) await load(job.id); })}><RefreshCw size={16} />重新读取</button></div>
    {error && <WorkspaceNotice tone="error">{error}</WorkspaceNotice>}
    <form className="planning-form" onSubmit={e => { e.preventDefault(); void action(start); }}>
      <div className="research-filters"><label htmlFor={`${id}-program`}>培养方案<select id={`${id}-program`} value={program} onChange={e => setProgram(e.target.value)}>{plans.map(p => <option key={programKey(p)} value={programKey(p)}>{p.major} · {p.version}级 · {p.program_type}</option>)}</select></label><label htmlFor={`${id}-year`}>决策基准年<input id={`${id}-year`} type="number" min={2020} max={2100} required value={year} onChange={e => setYear(e.target.valueAsNumber)} /></label><label htmlFor={`${id}-rounds`}>生成与修订轮数<select id={`${id}-rounds`} value={iterations} onChange={e => setIterations(Number(e.target.value))}><option value={1}>1轮 · 首版检查</option><option value={2}>2轮 · 首版后修订</option><option value={3}>3轮 · 再复核修订</option></select></label><label htmlFor={`${id}-conversion`}>每门课理论转实践上限<select id={`${id}-conversion`} value={conversion} disabled={selectedPlan.structural_adjustments_allowed === false} onChange={e => setConversion(Number(e.target.value))}><option value={0}>0% · 保持学时结构</option><option value={0.25}>原总学时的25%</option><option value={0.5}>原总学时的50%</option></select></label></div>
      <label className="planning-goal" htmlFor={`${id}-goal`}>分析目标<textarea id={`${id}-goal`} minLength={4} maxLength={600} rows={3} required value={goal} onChange={e => setGoal(e.target.value)} /></label>
      {focus.length > 0 && <label><input type="checkbox" checked={useSkillFocus} onChange={e => setUseSkillFocus(e.target.checked)} /> 用岗位原文技能推断培养核查项 · {focus.map(s => s.label).join("、")}</label>}
      <div className="research-policy-list">
        <h5>政策依据</h5>
        {policyEvidence.length > 0 && <ul>{policyEvidence.map((passage) => (
          <li key={passage.id}>
            <span>{passage.filename} · 第 {passage.page} 页{passage.method === "ocr_unreviewed" ? " · OCR 待核对" : ""}</span>
            <button type="button" disabled={busy} aria-label={`移除 ${passage.filename} 第 ${passage.page} 页`} onClick={() => onRemovePolicy(passage)}>移除</button>
          </li>
        ))}</ul>}
        <button type="button" disabled={busy} onClick={onPolicySearch}>检索并选择政策原文</button>
      </div>
      <div className="planning-submit"><p>需求范围：{scope.start_year}—{scope.end_year}，{meta.region} · {profileLabel}{taskScope.family === null ? " · 全部岗位组" : ` · ${profileFamilies[taskScope.family]}`}。专项样本不代表该专业全部就业方向。保留原课程总学分与学时。</p><button className="research-primary" type="submit" disabled={busy || running || !selectedPlan}><Play size={16} />{running ? "任务运行中" : "生成分析方案"}</button></div>
    </form>
    {!!meta.program_readiness?.some(p => p.status === "partial_sources") && <details className="research-details"><summary>部分专业仍需完整培养方案</summary>{meta.program_readiness.filter(p => p.status === "partial_sources").map(p => <p key={p.major}><strong>{p.major}：</strong>{p.missing.join("；")}。{p.notice}</p>)}</details>}
    {history.length > 0 && <details className="research-details"><summary>已保存任务 · {history.length}项</summary><div className="planning-history">{history.map(j => <button type="button" key={j.id} disabled={busy} aria-pressed={j.id === job?.id} onClick={() => void action(() => load(j.id))}><span>{j.request.major} · {j.request.version}级<small>{j.scope.start_year}—{j.scope.end_year} · {new Date(j.created_at).toLocaleString("zh-CN")}{j.catalog_digest !== meta.digest ? " · 历史资料" : ""}</small></span><span>{statusLabels[j.status] ?? j.status}</span></button>)}</div></details>}
    {!job && !busy && <p className="research-empty">还没有方案任务。提交后会保存输入快照，离开页面也可重新读取。</p>}
    {job && <section className="planning-result" aria-label="保存的分析任务"><div className="planning-heading"><div><h4>{job.request.major} · {statusLabels[job.status] ?? job.status}</h4><p className="research-note">任务范围：{job.institution} · {job.region} · {job.scope.start_year}—{job.scope.end_year} · {job.request.version}级 · 最多{job.request.max_iterations}轮{job.catalog_digest !== meta.digest ? "；采用历史资料快照" : ""}</p></div>{job.result && <a className="planning-download" href={`${RESEARCH_BASE}/planning/runs/${encodeURIComponent(job.id)}/export`} download><ArrowDownToLine size={16} />下载报告与复算包</a>}</div>
      {job.input_coverage && <p className="research-note">本次原件纳入{job.input_coverage.course_count}门有学分与总学时的课程，{job.input_coverage.unresolved_rows}行待核对。缺失的分项保持“未列明”，未据此核验完整毕业约束或实验资源变化。</p>}
      {(job.has_demand_movement || !!job.policy_sources?.length) && (
        <div className="research-policy-list">
          <h5>任务依据快照</h5>
          <div className="research-actions">
            {job.has_demand_movement && <button type="button" disabled={busy} onClick={() => void action(() => openEvidence("demand_movement"))}>查看同口径需求变化</button>}
            {job.policy_sources?.map((item) => (
              <button type="button" key={item.id} disabled={busy} onClick={() => void action(() => openEvidence(item.id))}>
                {item.filename} · 第 {item.page} 页{item.method === "ocr_unreviewed" ? " · OCR 待核对" : ""}
              </button>
            ))}
          </div>
        </div>
      )}
      <div className="planning-progress" role="status" aria-live="polite">{running && <span className="planning-working-dot" />}{running ? `${job.phase === "semantic_review" ? "正在核对结论与原文支持" : job.phase === "revise" ? "正在根据检查与内容反馈修订" : job.phase === "generate" ? "正在生成候选方案" : "等待程序执行"}；已保存${job.iterations.length}轮。` : `已保存${job.iterations.length}轮。`}</div>
      {job.error && <WorkspaceNotice tone="error">{job.error}</WorkspaceNotice>}
      {["failed", "interrupted", "queued"].includes(job.status) && <button type="button" disabled={busy} onClick={() => void action(async () => { const value = await researchApi<Job>(`/planning/runs/${job.id}/resume`, { method: "POST" }); if (alive.current) setJob(value); })}>恢复已保存任务</button>}
      {job.iterations.length > 0 && <div className="planning-iterations" aria-label="修订版本">{job.iterations.map((v, i) => <button type="button" key={v.iteration} aria-pressed={active === i} onClick={() => setActive(i)}>第{v.iteration}轮 · {v.review.valid ? (v.quality_review?.review.blocking_issue_count ? "内容需修订" : "数理检查通过") : "数理需修订"}</button>)}</div>}
      {entry && <><p className="research-note">此处“检查”指结构、引用编号与学时等约束。分析依据是否充分、方案是否有效仍需独立复核。</p>{entry.review.errors.length > 0 && <WorkspaceNotice tone="error"><strong>本轮发现的问题</strong><ul>{entry.review.errors.map((value, i) => <li key={i}>{displayIssue(value)}</li>)}</ul></WorkspaceNotice>}
        {entry.quality_review && <section aria-label="本轮模型内容复核"><h5>模型内容复核</h5><p className="research-note">与生成步骤分开提示，核对原文、推断强度、方案必要性与验证设计。这是模型复核建议，尚非独立专家或实际教学效果验收。</p>{entry.quality_review.review.summary && <p>{entry.quality_review.review.summary}</p>}{entry.quality_review.review.errors.length > 0 && <WorkspaceNotice tone="error"><strong>内容复核记录未通过格式或引文检查</strong><ul>{entry.quality_review.review.errors.map((e, i) => <li key={i}>{e}</li>)}</ul></WorkspaceNotice>}{entry.quality_review.review.checks.map((q, i) => <details className="research-details" key={i} open={q.severity === "blocker"}><summary>{qualityLabels[q.criterion] ?? q.criterion} · {q.verdict === "needs_revision" ? "建议修订" : q.verdict === "insufficient_evidence" ? "证据仍有限" : "本轮未发现明确问题"}{q.severity === "blocker" ? " · 阻断建议" : ""}</summary><p>{q.explanation}</p>{q.quote && <blockquote>{q.quote}</blockquote>}<p>修订建议：{q.suggestion}</p>{references(q.evidence_ids)}</details>)}</section>}
        {candidate && <><h4>{candidate.title}</h4><p className="planning-summary">{candidate.summary}</p><h5>三维差距诊断</h5>{candidate.findings.map((f, i) => <details className="research-details" key={i} open={i === 0}><summary>{dimensionLabels[f.dimension] ?? f.dimension}</summary><p>{f.finding}</p><p className="research-note">边界：{f.limitation}</p>{references(f.evidence_ids)}</details>)}
          {!!candidate.source_support?.length && <><h5>原文支持与解释边界</h5>{candidate.source_support.map((s, i) => <details className="research-details" key={i}><summary>{({ source_fact: "原件事实", inference: "有边界推断", design_proposal: "拟议设计" } as Record<string, string>)[s.interpretation] ?? "待复核解释"} · {s.target.startsWith("course:") ? (sourceCourses[s.target.slice(7)]?.name ?? s.target.slice(7)) : dimensionLabels[s.target] ?? s.target}</summary><p>{s.statement}</p><blockquote>{s.quote}</blockquote><p className="research-note">支持范围：{s.limitation}。引文定位检查通过不代表语义或教学效果已被验证。</p>{references([s.evidence_id])}</details>)}</>}
          <h5>课程内容与学时调整</h5>{candidate.courses.map(c => <details className="research-details" key={c.course_id}><summary>{sourceCourses[c.course_id]?.name ?? c.course_id} · 拟议理论{c.theory_hours ?? '未列明'} / 实验{c.experiment_hours ?? '未列明'} / 实践{c.practice_hours ?? '未列明'}学时</summary>{sourceCourses[c.course_id] && <p className="research-note">{c.course_id} · 原课程理论{sourceCourses[c.course_id].theory_hours ?? "见原文"} / 实验{sourceCourses[c.course_id].experiment_hours ?? "见原文"} / 实践{sourceCourses[c.course_id].practice_hours ?? "见原文"}学时，{sourceCourses[c.course_id].credits}学分。</p>}<p>{c.rationale}</p><ul>{c.modules.map((m, i) => <li key={i}>{m.name} · {m.hours}学时{m.hours_type ? ` · ${learningLabels[m.hours_type] ?? m.hours_type}` : ""}</li>)}</ul><p>考核：{c.assessment}</p>{references(c.evidence_ids)}</details>)}
          {entry.review.comparison && <div className="planning-comparison"><p>{entry.review.comparison.population}</p><table><caption>同一组涉及课程：原方案与候选方案</caption><thead><tr><th>指标</th><th>原方案</th><th>候选方案</th></tr></thead><tbody>{[["hours", "总学时"], ["credits", "学分"], ["theory_hours", "理论学时"], ["experiment_hours", "实验学时"], ["practice_hours", "实践学时"]].map(([key, label]) => <tr key={key}><th>{label}</th><td data-label="原方案">{entry.review.comparison!.baseline[key] ?? '原件未列明'}</td><td data-label="候选方案">{entry.review.comparison!.proposal[key] ?? '原件未列明'}</td></tr>)}</tbody></table><p className="research-note">这是课程供给结构变化，未将其换算为学生能力提升、就业率或收入收益。</p></div>}
          {entry.review.route_comparison && <details className="research-details"><summary>三条路线与资源条件比较</summary><div className="planning-comparison"><table><caption>同一组课程，按每门课一个教学班开出一次计算</caption><thead><tr><th>路线</th><th>理论/实验/实践</th><th>新增实验课时</th></tr></thead><tbody>{entry.review.route_comparison.rows.map(r => <tr key={r.route}><th>{r.label}</th><td data-label="理论/实验/实践">{r.after.theory_hours}/{r.after.experiment_hours}/{r.after.practice_hours}</td><td data-label="新增实验课时">{r.extra_experiment_hours_if_all_offered_once}</td></tr>)}</tbody></table><p>{entry.review.route_comparison.resource_grid_origin}</p>{entry.review.route_comparison.rows.map(r => <p key={r.route}>{r.label}：{entry.review.route_comparison!.resource_stress.filter(v => v.route === r.route).map(v => `${v.additional_experiment_hours_available}课时预算${v.hour_budget_feasible ? "满足" : "不足"}`).join("；")}。</p>)}<p className="research-note">{entry.review.route_comparison.interpretation}</p></div></details>}
          {entry.review.route_comparison?.implementation_validation && <ImplementationScenarios data={entry.review.route_comparison.implementation_validation} labels={entry.review.route_comparison.rows} budgetCeiling={Math.max(0, ...entry.review.route_comparison.resource_stress.map(item => item.additional_experiment_hours_available))} />}
          <h5>方向与分流</h5>{candidate.directions.map((d, i) => <details className="research-details" key={i}><summary>{d.name}</summary><p>岗位组：{d.family_ids.map(f => job.family_labels[f]).join("、")}</p><p>课程：{d.course_ids.join("、")}</p><p>准入：{d.entry_rule}</p><p>容量：{d.capacity_condition}</p><p>转向：{d.transfer_rule}</p></details>)}
          <h5>招生反馈 · 讨论参数</h5><p>{candidate.admissions.metric_definition}</p><p>{candidate.admissions.trigger}</p><p>观察{candidate.admissions.observation_years}年，年度调整上限{candidate.admissions.change_limit_percent}%。</p><p>{candidate.admissions.resource_gate}</p><p>{candidate.admissions.rollback}</p>
          {entry.review.enrollment_feedback && <details className="research-details"><summary>查看就业反馈规则的实际计算</summary><p>{entry.review.enrollment_feedback.ready ? `同口径近期观测齐备，${entry.review.enrollment_feedback.triggered ? "触发规模复核" : "未触发下调复核"}。` : `当前不足以触发招生调整，需核对${entry.review.enrollment_feedback.required_feedback_cohorts.join("、")}届同口径反馈；本次保持规模。`}</p><table><caption>当前原始观测 · {entry.review.enrollment_feedback.metric === "employed_share" ? "直接就业人数占毕业总数" : entry.review.enrollment_feedback.metric === "destination_rate" ? "含升学的去向落实" : "专业对口"}</caption><thead><tr><th>届别</th><th>原始比例</th></tr></thead><tbody>{entry.review.enrollment_feedback.observations.map(o => <tr key={o.cohort}><td data-label="届别">{o.cohort}</td><td data-label="原始比例">{(o.value * 100).toFixed(2)}%</td></tr>)}</tbody></table><p>条件建议幅度：{entry.review.enrollment_feedback.conditional_suggested_change_percent}%；未执行实际招生变更。新招生的四年培养结果最早在{entry.review.enrollment_feedback.first_new_intake_graduation_year}年观察。</p><p className="research-note">{entry.review.enrollment_feedback.notice}</p></details>}
          <h5>效果验证设计</h5>{candidate.validation.map((v, i) => <details className="research-details" key={i}><summary>{v.metric}</summary><p>{v.method}</p><p>基线：{v.baseline}</p><p className="research-note">不确定性：{v.uncertainty}</p></details>)}
          <h5>风险与应对</h5>{candidate.risks.map((r, i) => <details className="research-details" key={i}><summary>{r.name} · {r.owner}</summary><p>关联课程：{r.course_ids.join("、")}</p><p>{r.consequence}</p><p>预警：{r.warning}</p><p>应对：{r.response}</p></details>)}
          <h5>假设与待复核事项</h5><ul>{[...candidate.assumptions, ...(entry.review.not_verified ?? [])].map((v, i) => <li key={i}>{v}</li>)}</ul><p className="research-note">{job.result?.selection_rule}</p></>}
      </>}
    </section>}
    {visible && evidence && <SidePanel open title={evidence.name ?? evidence.filename ?? (evidence.id === "market" ? "任务需求统计" : "任务来源证据")} onClose={() => setEvidence(null)}>
      <div className="research-source-detail">
        <p>{evidence.source_id ? `来源 ${evidence.source_id} · 第 ${evidence.page} 页` : evidence.notice}</p>
        {evidence.method === "ocr_unreviewed" && <p>OCR 提取，待回看原件。</p>}
        {evidence.sha256 && <p className="research-hash">SHA256 {evidence.sha256}</p>}
        <pre>{evidence.quote ?? JSON.stringify(evidence.facts ?? evidence.records, null, 2)}</pre>
      </div>
    </SidePanel>}
  </div>;
}

function ImplementationScenarios({ data, labels, budgetCeiling }: { data: ImplementationValidation; labels: RouteComparison["rows"]; budgetCeiling: number }) {
  const [scenario, setScenario] = useState("baseline");
  const required = data.rows.find(row => row.route === "balanced_practice")?.additional_experiment_hours_required ?? 0;
  return <details className="research-details"><summary>三情景：教学供给与实施缺口</summary>
    <p>{data.unit}</p><p>新增实验完成0%、50%、100%是压力条件，分别标为悲观、基准、乐观，不是发生概率或能力提升预测。仅在新增实验预算和其他资源门通过时讨论实施。</p>
    <p><strong>结构调整候选需要新增实验 {required} 课时。</strong>当前压力测试预算最高 {budgetCeiling} 课时，{required > budgetCeiling ? "所测预算均不足；先保持原学时结构讨论内容试点，不能按此候选直接实施。" : "仅表示部分声明预算满足课时条件，仍须核定真实师资、机位和教学审批。"}</p>
    <div className="planning-iterations" role="group" aria-label="实验执行情景">{[["pessimistic", "悲观 · 完成0%"], ["baseline", "基准 · 完成50%"], ["optimistic", "乐观 · 完成100%"]].map(([id, label]) => <button type="button" key={id} aria-pressed={scenario === id} onClick={() => setScenario(id)}>{label}</button>)}</div>
    <table className="planning-scenario-table"><caption>同组课程与现状比较 · 单位：课时</caption><thead><tr><th>路线</th><th>理论变化</th><th>实验及实践变化</th><th>未补回教学缺口</th></tr></thead><tbody>{data.rows.filter(row => row.scenario === scenario).map(row => <tr key={`${row.major}-${row.route}`}><th scope="row">{labels.find(label => label.major === row.major && label.route === row.route)?.label ?? row.route}</th><td data-label="理论变化">{row.theory_hour_delta}</td><td data-label="实验及实践变化">{row.practical_hour_delta}</td><td data-label="未补回教学缺口">{row.undelivered_hours_if_no_recovery}</td></tr>)}</tbody></table>
    <p>{data.policy}</p><p className="research-note">{data.interpretation}</p>
  </details>;
}
