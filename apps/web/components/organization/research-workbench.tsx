"use client";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { ArrowDownToLine, ArrowUpRight, LoaderCircle, RefreshCw, Search, Upload } from "lucide-react";
import { RESEARCH_BASE, researchApi, type ResearchScope, type ResearchState, type MarketResult, type CampusData, type ReferenceData, type Passage, type AdEvidence, type AssociationMatrix, type DemandMovement } from "@/lib/research";
import { SidePanel, Status } from "./workspace-controls";
import { WorkspaceLoading, WorkspaceNotice } from "./workspace-feedback";
import { SkillDecisionPanel } from "./skill-decision-panel";
import { JobSkillAnalysis } from "./job-skill-analysis";
import { PlanningWorkbench } from "./planning-workbench";
import { CurriculumUploadWorkbench } from "./curriculum-upload-workbench";
import "./research-workbench.css";
import type { ResearchDisplayContext, SkillFocus } from "@/lib/research";

const number = (n: number) => new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 1 }).format(n);
const percent = (n: number) => `${(n * 100).toFixed(1)}%`;
const pointChange = new Intl.NumberFormat("zh-CN", { signDisplay: "always", maximumFractionDigits: 2 });
const labels: Record<string, string> = { changed: "同码内容变化", recoded_candidate: "可能改码", added_candidate: "新增候选", removed_candidate: "移出候选" };
const defaults: ResearchScope = { start_year: 2023, end_year: 2025, source: "all", family: null, experience: null, bachelor_only: false, market_profile: "digital" };
const researchViews = new Set(["market", "curriculum", "reference", "search", "planning"]);
type Detail = { title: string; text: string; citation: string; hash?: string; url?: string };
function safeUrl(url?: string) { try { const u = new URL(url ?? ""); return ["https:", "http:"].includes(u.protocol) ? u.href : undefined; } catch { return undefined; } }

export function ResearchWorkbench({ onContextChange }: { onContextChange?: (value: ResearchDisplayContext) => void }) {
  const uid = useId();
  const [state, setState] = useState<ResearchState | null>(null);
  const [scope, setScope] = useState(defaults);
  const [result, setResult] = useState<MarketResult | null>(null);
  const [campus, setCampus] = useState<CampusData | null>(null);
  const [reference, setReference] = useState<ReferenceData | null>(null);
  const [view, setView] = useState("market");
  const [planningOpened, setPlanningOpened] = useState(false);
  const [skillFocus, setSkillFocus] = useState<SkillFocus[]>([]);
  const [selected, setSelected] = useState("");
  const [metric, setMetric] = useState("income_6m");
  const [group, setGroup] = useState("软件工程");
  const [text, setText] = useState("");
  const [kind, setKind] = useState("all");
  const [hits, setHits] = useState<Passage[] | null>(null);
  const [selectedPolicies, setSelectedPolicies] = useState<Passage[]>([]);
  const [searched, setSearched] = useState("");
  const [detail, setDetail] = useState<Detail | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [importOpen, setImportOpen] = useState(false);
  const request = useRef<AbortController | null>(null);
  const skillEvidence = useRef<HTMLHeadingElement>(null);
  const meta = state?.catalog;
  const profileFamilies = meta?.market_profiles?.find(p => p.id === scope.market_profile)?.families ?? meta?.market.families ?? [];
  useEffect(() => {
    if (meta && view !== "planning") onContextChange?.({ institution: meta.institution, major: meta.input_origin === "user_uploaded_document" ? meta.major : meta.market_profiles?.find(p => p.id === scope.market_profile)?.majors.join(" / ") ?? meta.major, source_documents: meta.source_documents, program_count: meta.plans.length + (meta.comparison_plans?.length ?? 0) });
  }, [meta, view, scope.market_profile, onContextChange]);
  const digest = meta?.digest;
  const dirty = !!result && (Object.keys(scope) as (keyof ResearchScope)[]).some(key => result.scope[key] !== scope[key]);
  const skill = result?.skills.find(s => s.id === selected);
  const run = useCallback(async (name: string, task: (signal: AbortSignal) => Promise<void>) => {
    request.current?.abort(); const c = new AbortController(); request.current = c;
    setBusy(name); setError(""); setNotice("");
    try { await task(c.signal); } catch (e) { if (!c.signal.aborted) setError(e instanceof Error ? e.message : "请求未完成，请重试。"); }
    finally { if (!c.signal.aborted) setBusy(""); }
  }, []);
  const refresh = useCallback(async (signal: AbortSignal) => { const next = await researchApi<ResearchState>("", { signal }); if (!signal.aborted) setState(next); }, []);
  useEffect(() => { void run("读取", refresh); return () => request.current?.abort(); }, [run, refresh]);
  useEffect(() => { const update = () => void run("读取", refresh); window.addEventListener("adaptlink:adaptation-changed", update); return () => window.removeEventListener("adaptlink:adaptation-changed", update); }, [run, refresh]);
  useEffect(() => {
    setResult(null); setSkillFocus([]); setCampus(null); setReference(null); setHits(null); setSelectedPolicies([]); setSelected(""); setDetail(null);
    const requested = new URL(window.location.href).searchParams.get("research") ?? "market";
    setView(researchViews.has(requested) ? requested : "market");
    setPlanningOpened(requested === "planning");
    if (meta) {
      const market = meta.market;
      let end = market.end_year;
      while (end > market.start_year && market.partial_years.includes(end)) end--;
      const plan = meta.plans.reduce((latest, p) => p.version > latest.version ? p : latest, meta.plans[0]);
      setScope({ ...defaults, start_year: Math.max(market.start_year, end - 4), end_year: end,
        market_profile: plan.market_profile_ids?.[0] ?? "digital", curriculum_source_id: plan.source_id ?? null });
    }
  // An immutable digest defines a catalog switch; saving a brief does not reset the view.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [digest]);
  const loadView = useCallback((next: string) => {
    if (!digest) return;
    if (next === "curriculum" && !campus) void run("课程", async signal => { const v = await researchApi<CampusData>(`/${digest}/campus`, { signal }); if (!signal.aborted) setCampus(v); });
    if (next === "reference" && !reference) void run("参照", async signal => { const v = await researchApi<ReferenceData>(`/${digest}/reference`, { signal }); if (!signal.aborted) setReference(v); });
  }, [digest, campus, reference, run]);
  function openView(next: string) {
    const url = new URL(window.location.href);
    url.searchParams.set("research", next);
    window.history.replaceState(null, "", url);
    if (view === next) loadView(next);
    if (next === "planning") setPlanningOpened(true);
    setView(next); setError("");
  }
  function togglePolicy(passage: Passage) {
    setSelectedPolicies((policies) => {
      const previous = policies.find((item) => item.id === passage.id);
      if (previous?.offset === passage.offset && previous) {
        return policies.filter((item) => item.id !== passage.id);
      }
      if (previous) return policies.map((item) => item.id === passage.id ? passage : item);
      return policies.length < 5 ? [...policies, passage] : policies;
    });
  }
  useEffect(() => {
    loadView(view);
  }, [view, loadView]);
  useEffect(() => {
    const handle = (event: Event) => { const next = ({ demand: "market", gap: "curriculum", design: "planning", verify: "planning", action: "planning" } as Record<string, string>)[(event as CustomEvent<string>).detail]; if (next) openView(next); };
    window.addEventListener("adaptlink:research-stage", handle);
    return () => window.removeEventListener("adaptlink:research-stage", handle);
  }, [digest, campus, reference]); // eslint-disable-line react-hooks/exhaustive-deps
  function showPassage(p: Passage) { setDetail({ title: p.filename, text: p.text ?? "", citation: `原件物理页/节 ${p.page} · ${p.kind}\n${p.method === "ocr_unreviewed" ? "OCR 提取，待回看原件" : "原文文本提取"}`, hash: p.sha256, url: p.url }); }
  function openId(id: string) { void run("原文", async signal => { const p = await researchApi<Passage>(`/${digest}/passages/${encodeURIComponent(id)}`, { signal }); if (!signal.aborted) showPassage(p); }); }
  function openCourse(sourceId: string, page: number) { void run("原文", async signal => { const p = await researchApi<Passage>(`/${digest}/sources/${encodeURIComponent(sourceId)}/pages/${page}`, { signal }); if (!signal.aborted) showPassage(p); }); }
  function openAd(ad: AdEvidence) { setDetail({ title: ad.title, text: ad.text, citation: `${ad.company} · ${ad.posted_at}\n${ad.source_file} · CSV 记录序号 ${ad.source_record}（不是物理行号）${ad.omitted_characters ? `\n正文另有 ${ad.omitted_characters} 字未收入样本` : ""}` }); }
  const years = meta ? Array.from({ length: meta.market.end_year - meta.market.start_year + 1 }, (_, i) => meta.market.start_year + i) : [];
  return <section className="research-workbench" aria-label="专业培养分析" aria-busy={!!busy}>
    <div className="organization-section-head"><div><h3>专业培养分析</h3><p>{meta ? `${meta.institution} · ${meta.major} · ${meta.region}` : "上传原始培养方案，自动整理后分析。关联的岗位、政策资料不足时，平台会列明需要补充的内容。"}</p></div><div className="research-actions"><button type="button" disabled={!!busy} onClick={() => void run("读取", refresh)}><RefreshCw size={16} />重新读取</button><button type="button" disabled={!!busy || !state?.storage_available} aria-expanded={importOpen} onClick={() => setImportOpen(v => !v)}><Upload size={16} />导入已有数据包</button></div></div>
    <div role="status" aria-live="polite">{busy && <p className="research-loading"><LoaderCircle size={16} className="animate-spin" />{busy}中…</p>}</div>
    {error && <WorkspaceNotice tone="error">{error}<button type="button" disabled={!!busy} onClick={() => void run("读取", refresh)}>重新读取</button></WorkspaceNotice>}
    {notice && <WorkspaceNotice tone="success">{notice}</WorkspaceNotice>}
    {state && !state.storage_available && <WorkspaceNotice tone="error">{state.message}</WorkspaceNotice>}
    {!meta && <section className="research-evidence" aria-label="直接分析岗位">
      <p className="research-note">粘贴一份岗位描述即可分析技能。首次使用可直接加载平台预训练参数。</p>
      <JobSkillAnalysis />
    </section>}
    {state?.storage_available && <CurriculumUploadWorkbench meta={meta} onStarted={async () => { await refresh(new AbortController().signal); setView("planning"); setImportOpen(false); }} />}
    {importOpen && <form className="research-import" onSubmit={e => { e.preventDefault(); if (!file) return; void run("导入", async signal => { const data = new FormData(); data.set("file", file); const next = await researchApi<ResearchState>("/catalog", { method: "POST", body: data, signal }); if (!signal.aborted) { setState(next); setImportOpen(false); setNotice("资料包已保存到当前账号。请选择范围并查询。"); } }); }}><label htmlFor={`${uid}-file`}>已有数据包（.json / .json.gz，最多 40 MB）<input id={`${uid}-file`} type="file" accept=".json,.gz" disabled={!!busy} onChange={e => setFile(e.target.files?.[0] ?? null)} /></label><button className="research-primary" type="submit" disabled={!file || !!busy}>导入并保存</button><p>用于已有岗位、政策等批量资料。上传培养方案PDF或DOCX请使用上方入口。</p></form>}
    {!state && !error && <WorkspaceLoading />}
    {meta && <>
      <div className="research-provenance"><Status tone="info">{meta.source_documents} 份有文本原件</Status><span>默认数字专项 {number(meta.market.counts.unique_ads)} 条招聘信息 · {meta.market.start_year}—{meta.market.end_year}</span><span>资料截止 {meta.market.date_range[1]}</span><code title={digest}>目录 {digest?.slice(0, 12)}</code></div>
      <div className="research-views" aria-label="研究视图">{[["market", "产业需求与课程线索"], ["curriculum", "培养方案"], ["search", "政策与原文"], ["planning", "方案生成与复核"], ["reference", "全国参照"]].map(([id, label]) => <button type="button" key={id} aria-pressed={view === id} disabled={!!busy} onClick={() => openView(id)}>{label}</button>)}</div>
      {planningOpened && <div hidden={view !== "planning"}>
        <PlanningWorkbench key={meta.digest} visible={view === "planning"} meta={meta} scope={scope} skillFocus={skillFocus} policyEvidence={selectedPolicies} onPolicySearch={() => openView("search")} onRemovePolicy={togglePolicy} onContextChange={onContextChange} />
      </div>}
      {view === "market" && <div><form className="research-filters" onSubmit={e => { e.preventDefault(); void run("查询", async signal => { const v = await researchApi<MarketResult>("/query", { method: "POST", signal, body: JSON.stringify({ digest, scope }) }); if (!signal.aborted) { setResult(v); setSelected(v.skills[0]?.id ?? ""); } }); }}>
        {!!meta.market_profiles?.length && <label>岗位专项<select value={scope.market_profile ?? "digital"} disabled={!!busy} onChange={e => setScope(v => ({ ...v, market_profile: e.target.value, family: null, curriculum_source_id: null }))}>{meta.market_profiles.map(p => <option value={p.id} key={p.id}>{p.label}</option>)}</select></label>}
        <label>诊断培养方案<select value={scope.curriculum_source_id ?? ""} disabled={!!busy} onChange={e => setScope(v => ({ ...v, curriculum_source_id: e.target.value || null }))}><option value="">专项内最新版本</option>{[...meta.plans, ...(meta.comparison_plans ?? [])].filter(p => p.source_id && (p.market_profile_ids ?? ["digital"]).includes(scope.market_profile ?? "digital")).map(p => <option key={p.source_id} value={p.source_id}>{p.major} · {p.version}级 · {p.program_type}</option>)}</select></label>
        <label>起始年<select value={scope.start_year} disabled={!!busy} onChange={e => setScope(v => ({ ...v, start_year: +e.target.value }))}>{years.map(y => <option key={y}>{y}</option>)}</select></label><label>截止年<select value={scope.end_year} disabled={!!busy} onChange={e => setScope(v => ({ ...v, end_year: +e.target.value }))}>{years.map(y => <option key={y}>{y}</option>)}</select></label>
        <label>岗位组<select value={scope.family ?? ""} disabled={!!busy} onChange={e => setScope(v => ({ ...v, family: e.target.value === "" ? null : +e.target.value }))}><option value="">全部相关岗位</option>{profileFamilies.map((f, i) => <option value={i} key={f}>{f}</option>)}</select></label>
        <label>数据来源<select value={scope.source} disabled={!!busy} onChange={e => setScope(v => ({ ...v, source: e.target.value as ResearchScope["source"] }))}><option value="all">两类来源合并去重</option><option value="listed">上市公司招聘来源</option><option value="graduate">毕业生招聘来源</option></select></label>
        <label>经验原文<select value={scope.experience ?? ""} disabled={!!busy} onChange={e => setScope(v => ({ ...v, experience: e.target.value === "" ? null : +e.target.value }))}><option value="">全部经验表述</option><option value="1">应届 / 无经验 / 校园</option><option value="2">明确写不限</option><option value="0">未填写</option><option value="3">其他表述</option></select></label>
        <label className="research-checkbox"><input type="checkbox" checked={scope.bachelor_only} disabled={!!busy} onChange={e => setScope(v => ({ ...v, bachelor_only: e.target.checked }))} />学历原文含本科 / 学士</label><button className="research-primary" type="submit" disabled={!!busy || scope.start_year > scope.end_year}><Search size={16} />查询资料</button>
      </form>{scope.start_year > scope.end_year && <p role="alert">起始年不能晚于截止年。</p>}<p className="research-note">{meta.market.partial_years.join("、")} 年资料不满全年。经验、学历筛选是原文字段规则，不能证明岗位适合所有应届本科生。</p>
      {dirty && <WorkspaceNotice tone="info">筛选已修改。下方仍为上次查询结果，点击“查询资料”更新。</WorkspaceNotice>}{!result && !busy && <p className="research-empty">选择范围后查询，查看去重招聘信息统计与可追溯课程线索。</p>}
      {result && <div className="research-result" key={JSON.stringify(result.scope)}><div className="research-result-head"><h4>{result.scope.start_year}—{result.scope.end_year} · {number(result.count)} 条去重招聘信息</h4><button type="button" disabled={!!busy || dirty} onClick={() => void run("保存", async signal => { const v = await researchApi<{ id: string }>("/briefs", { signal, method: "POST", body: JSON.stringify({ digest, scope: result.scope }) }); await refresh(signal); if (!signal.aborted) setNotice(`研究简报已保存，编号 ${v.id.slice(0, 8)}。可在页末下载支撑包。`); })}>保存本次研究简报</button></div><p className="research-note">{result.interpretation}</p><div className="research-audit"><span>招聘月薪中点的中位区间：{result.salary_median_interval ? `${number(result.salary_median_interval.low)}—${result.salary_median_interval.high === null ? "上界未封顶" : number(result.salary_median_interval.high)} 元/月` : "无有效区间"}</span><span>有效薪资 {number(result.salary_median_interval?.n ?? 0)} 条</span><span>薪资缺失或无效 {number(result.quality.salary_unknown ?? 0)} 条</span></div>
        {result.demand_movement && (
          <DemandMovementPanel
            movement={result.demand_movement}
            onSelect={(id) => {
              setSelected(id);
              requestAnimationFrame(() => skillEvidence.current?.focus());
            }}
          />
        )}
        {!!result.count && !dirty && (
          <div className="research-actions research-next-actions">
            <button type="button" disabled={!!busy} onClick={() => { setSkillFocus([]); openView("search"); }}>核对政策原文</button>
            <button type="button" disabled={!!busy} onClick={() => { setSkillFocus([]); openView("planning"); }}>准备调整方案 <ArrowUpRight size={16} aria-hidden="true" /></button>
          </div>
        )}
        {!result.decision && digest && <JobSkillAnalysis key={digest + JSON.stringify(result.scope)} digest={digest} scope={result.scope} />}
        {result.decision && digest && <SkillDecisionPanel key={digest + JSON.stringify(result.scope)} decision={result.decision} result={result} digest={digest} open={openCourse}
          onPlan={result.count && !dirty ? (focus) => {
            setSkillFocus(focus ?? []);
            setScope({ ...result.scope, curriculum_source_id: result.decision?.plan.source_id ?? null });
            openView("planning");
          } : undefined} />}
        {!result.count ? <p className="research-empty">此筛选下没有招聘信息，请放宽范围后重试。</p> : <div className="research-split"><div><h4>招聘信息原文术语提及</h4><p className="research-note">点击术语核对课程与岗位证据。分母为本次查询的 {number(result.count)} 条去重招聘信息。</p><div className="research-skills">{result.skills.slice(0, 24).map(s => <button type="button" key={s.id} aria-pressed={selected === s.id} onClick={() => setSelected(s.id)}><span>{s.label}</span><span className="research-bar" aria-hidden="true"><i style={{ width: percent(s.share) }} /></span><span>{percent(s.share)}</span></button>)}</div></div><div className="research-evidence"><h4 ref={skillEvidence} tabIndex={-1}>{skill?.label} · 证据核对</h4>{skill && <><p className="research-note">{number(skill.count)} 条招聘信息提及；{result.curriculum_version} 版课程标题命中 {skill.course_titles.length} 项。</p><h5>课程标题线索</h5>{skill.course_titles.map(c => <button className="research-source" type="button" key={c.course_id} disabled={!!busy} onClick={() => openCourse(c.source_id, c.page)}><span>{c.name}<small>{c.course_id} · {c.credits} 学分 · 原件第 {c.page} 页</small></span><ArrowUpRight size={16} /></button>)}{!skill.course_titles.length && <p className="research-note">标题未检到该术语。需再查大纲与考核，不能据此判定课程缺失。</p>}<h5>其他方案 · 课程标题线索</h5>{skill.comparison_course_titles?.map(c => <button className="research-source" type="button" key={`${c.source_id}:${c.course_id}`} disabled={!!busy} onClick={() => openCourse(c.source_id, c.page)}><span>{c.name}<small>{c.major} · {c.version} 级 · {c.course_id} · {c.credits} 学分 · 第 {c.page} 页</small></span><ArrowUpRight size={16} /></button>)}{!skill.comparison_course_titles?.length && <p className="research-note">当前对照资料未检到同名术语，仍需核对课程内容。</p>}<h5>岗位原文样本</h5>{result.examples.filter(a => a.excerpts.some(q => q.skill_id === skill.id)).slice(0, 4).map(a => <button type="button" className="research-source" key={a.id} onClick={() => openAd(a)}><span>{a.title}<small>{a.company} · {a.posted_at}</small></span><ArrowUpRight size={16} /></button>)}{!result.examples.some(a => a.excerpts.some(q => q.skill_id === skill.id)) && <p className="research-note">有界证据样本未含此术语的样本；总体计数仍由全部合格记录计算。</p>}</>}</div></div>}
        <details className="research-details"><summary>年度分布与统计规则</summary><ul>{result.years.map(y => <li key={y.year}>{y.year}：{number(y.count)} 条{y.partial ? "（不满全年）" : ""}</li>)}</ul>{Object.entries(meta.market.rules).map(([k, v]) => <p key={k}>{v}</p>)}</details>
      </div>}</div>}
      {view === "curriculum" && (campus ? <div className="research-curriculum"><h4>{campus.institution} · 培养方案</h4><div className="research-audit">{campus.plans.map(p => <span key={p.version}>{p.version} 级：最低 {p.minimum_credits ?? "原件未明确"} 学分 · {p.courses.length} 条有代码记录</span>)}</div><p className="research-note">记录含可选课程，不能把全部记录的学分相加作为毕业要求。同名异码仅提示可能改码。</p><details className="research-details"><summary>查看 {campus.course_changes.length} 项版本变化候选</summary><table><thead><tr><th>类别</th><th>2023 版</th><th>2024 版</th></tr></thead><tbody>{campus.course_changes.map((c, i) => <tr key={i}><td data-label="类别">{labels[c.type] ?? c.type}</td><td data-label="2023 版">{c.before ? `${c.before.name} · ${c.before.course_id} · ${c.before.credits}学分` : "未识别同码/同名项"}</td><td data-label="2024 版">{c.after ? `${c.after.name} · ${c.after.course_id} · ${c.after.credits}学分` : "未识别同码/同名项"}</td></tr>)}</tbody></table></details>
        <CurriculumEvidence campus={campus} open={openCourse} busy={!!busy} />{campus.case_analysis.pathways.length > 0 && <details className="research-details"><summary>人工参考案例（非本次AI生成）</summary><h4>现有选修课组合草案</h4><p className="research-note">研究建议，尚非学校批准的方向。保留基础必修和原件声明的毕业要求，不假定师资、容量或招生人数。</p>{campus.case_analysis.pathways.map(p => <details className="research-details" key={p.id}><summary>{p.label} · 选修组合 {p.elective_credits} 学分</summary><div className="research-path-groups">{p.groups.map(g => <div key={g.label}><h5>{g.label}组 · {g.credits} 学分</h5>{g.courses.map(c => <button type="button" className="research-source" disabled={!!busy} key={c.course_id} onClick={() => openCourse(c.source_id, c.page)}><span>{c.name}<small>{c.credits} 学分 · {c.hours} 学时 · 原件第 {c.page} 页</small></span><ArrowUpRight size={16} /></button>)}</div>)}</div><p className="research-note">{p.limitation}</p></details>)}<h4>四年推进安排</h4><ol className="research-timeline">{campus.case_analysis.implementation.map(y => <li key={y.year}><strong>第 {y.year} 年</strong><span>{y.action}</span></li>)}</ol><h4>风险与待确认事项</h4>{campus.case_analysis.risks.map(r => <p className="research-risk" key={r.name}><strong>{r.name}</strong>{r.response}</p>)}<ul className="research-remaining">{campus.case_analysis.remaining.map(r => <li key={r}>{r}</li>)}</ul></details>}
      </div> : !busy && <button type="button" onClick={() => openView("curriculum")}>重试读取培养资料</button>)}
      {view === "reference" && (reference ? <div><div className="research-filters"><label>总体<select value={group} onChange={e => setGroup(e.target.value)}>{Array.from(new Set(reference.rows.map(r => r.group))).sort().map(g => <option key={g}>{g}</option>)}</select></label><label>报告原指标<select value={metric} onChange={e => setMetric(e.target.value)}>{Object.entries(reference.metrics).map(([id, m]) => <option key={id} value={id}>{m.label}</option>)}</select></label></div><p className="research-note">{reference.interpretation} {reference.metrics[metric]?.note}</p><table><thead><tr><th>毕业届别</th><th>{reference.metrics[metric]?.label}</th><th>原件定位</th></tr></thead><tbody>{reference.rows.filter(r => r.group === group && r.metric === metric).map(r => <tr key={r.cohort}><td data-label="毕业届别">{r.cohort} 届</td><td data-label="报告值">{number(r.value)} {reference.metrics[metric].unit}</td><td data-label="原件定位">{r.sources.map(s => <button type="button" disabled={!!busy} key={s.filename} onClick={() => openId(`${s.sha256.slice(0, 24)}:${s.page}:0`)}>{s.filename.replace("employment-report-", "报告 ").replace(".pdf", "")} · 第 {s.page} 页 · {s.table}</button>)}</td></tr>)}</tbody></table>{!reference.rows.some(r => r.group === group && r.metric === metric) && <p className="research-empty">尚未整理此总体与指标的同口径数值，不使用其他学科或全校数据填补。</p>}</div> : !busy && <button type="button" onClick={() => openView("reference")}>重试读取全国参照</button>)}
      {view === "search" && <div><form className="research-filters" onSubmit={e => { e.preventDefault(); void run("检索", async signal => { const v = await researchApi<{ items: Passage[] }>("/search", { signal, method: "POST", body: JSON.stringify({ digest, text, kind }) }); if (!signal.aborted) { setHits(v.items); setSearched(text); } }); }}><label className="research-search-input">关键词（多个词用空格分开）<input value={text} minLength={2} maxLength={80} required placeholder="例如：软件 产业 人才" disabled={!!busy} onChange={e => setText(e.target.value)} /></label><label>资料类别<select value={kind} disabled={!!busy} onChange={e => setKind(e.target.value)}><option value="all">全部原文</option><option value="provided_policy">政策原件</option><option value="industry_interpretation">省级产业解读</option><option value="case_curriculum">本校培养方案</option><option value="case_syllabus">课程大纲</option><option value="national_report">全国就业报告</option></select></label><button type="submit" className="research-primary" disabled={!!busy || text.trim().length < 2}><Search size={16} />检索原文</button></form><div className="research-actions research-next-actions">
          <span role="status">已选 {selectedPolicies.length} / 5 个政策片段</span>
          {selectedPolicies.length > 0 && <button type="button" disabled={!!busy} onClick={() => openView("planning")}>带入方案任务 <ArrowUpRight size={16} aria-hidden="true" /></button>}
        </div>
        <p className="research-note">按关键词检索资料。可选择政策原件作为方案依据，OCR 片段须回看原件。</p>{hits !== null && <p className="research-note">“{searched}” · 展示最相关的 {hits.length} 个片段（最多 20 个）</p>}{hits?.map(p => <article className="research-hit" key={p.id}><button type="button" disabled={!!busy} onClick={() => openId(p.id)}>{p.filename} · 第 {p.page} 页<ArrowUpRight size={16} /></button><p>{p.excerpt}</p><small>{p.kind} · {p.method === "ocr_unreviewed" ? "OCR 待核对" : "原文文本"}</small>
          {p.kind === "provided_policy" && (
            <button
              type="button"
              className="research-policy-select"
              aria-label={`选入方案依据 · ${p.filename} · 第 ${p.page} 页`}
              aria-pressed={selectedPolicies.some((item) => item.id === p.id && item.offset === p.offset)}
              disabled={!!busy || (selectedPolicies.length >= 5 && !selectedPolicies.some((item) => item.id === p.id))}
              onClick={() => togglePolicy(p)}
            >
              {selectedPolicies.some((item) => item.id === p.id && item.offset === p.offset) ? "已选入方案依据" : "选入方案依据"}
            </button>
          )}
        </article>)}{hits?.length === 0 && <p className="research-empty">没有检到片段。请缩短关键词或更换类别后重试。</p>}</div>}
      {state && state.briefs.length > 0 && <div className="research-saved"><h4>已保存研究简报</h4>{state.briefs.map(b => <div key={b.id}><span>{b.scope.start_year}—{b.scope.end_year} · {b.id.slice(0, 8)}{b.catalog_digest !== digest ? " · 历史资料版本" : ""}</span><a href={`${RESEARCH_BASE}/briefs/${encodeURIComponent(b.id)}/export`} download><ArrowDownToLine size={16} />下载可复算支撑包</a></div>)}</div>}
    </>}
    <SidePanel open={!!detail} title={detail?.title ?? "原文证据"} onClose={() => setDetail(null)}><div className="research-source-detail"><p>{detail?.citation}</p>{detail?.hash && <p className="research-hash">SHA256 {detail.hash}</p>}{safeUrl(detail?.url) && <a href={safeUrl(detail?.url)} target="_blank" rel="noopener noreferrer">打开登记来源<ArrowUpRight size={16} /></a>}<pre>{detail?.text}</pre></div></SidePanel>
  </section>;
}

function DemandMovementPanel({ movement, onSelect }: { movement: DemandMovement; onSelect: (id: string) => void }) {
  const [earlier, later] = movement.years;
  return (
    <section className="research-demand-movement" aria-label="产业需求变化">
      <h4>产业需求变化</h4>
      {movement.status === "insufficient_data" ? (
        <p className="research-note">需要两个连续的完整年份，每年不少于 {movement.minimum_per_year} 条同口径招聘信息。可在年度分布中核对样本数量。</p>
      ) : (
        <>
          <p className="research-note">{earlier.year} 年 {number(earlier.count)} 条 · {later.year} 年 {number(later.count)} 条。{movement.notice}</p>
          {movement.skills.length ? (
            <table>
              <caption className="sr-only">按提及比例变化幅度排序的技能</caption>
              <thead><tr><th scope="col">技能</th><th scope="col">{earlier.year} 年提及</th><th scope="col">{later.year} 年提及</th><th scope="col">变化（百分点）</th></tr></thead>
              <tbody>{movement.skills.map((skill) => (
                <tr key={skill.id}>
                  <td data-label="技能"><button type="button" onClick={() => onSelect(skill.id)}>{skill.label}</button></td>
                  <td data-label={`${earlier.year} 年`}>{number(skill.before)} / {number(earlier.count)}（{percent(skill.before / earlier.count)}）</td>
                  <td data-label={`${later.year} 年`}>{number(skill.after)} / {number(later.count)}（{percent(skill.after / later.count)}）</td>
                  <td data-label="百分点">{pointChange.format(skill.delta_pp)}</td>
                </tr>
              ))}</tbody>
            </table>
          ) : <p className="research-note">没有检测到提及比例发生变化的技能。</p>}
        </>
      )}
    </section>
  );
}

function MatrixEvidence({ matrix, label, open, busy }: { matrix: AssociationMatrix; label: string; open: (source: string, page: number) => void; busy: boolean }) {
  return <details className="research-details">
    <summary>{label} · 正式课程与毕业要求关联（{matrix.rows.length} 行）</summary>
    <p>{matrix.interpretation}</p>
    {matrix.outcomes.map(outcome => {
      const rows = matrix.rows.filter(row => row.outcome_ids.includes(outcome.id));
      const pages = [...new Set(rows.map(row => row.page))];
      return <details className="research-details" key={outcome.id}>
        <summary>{outcome.label} · 关联 {outcome.mapped_rows} 行</summary>
        <p>{rows.map(row => row.name).join("、")}</p>
        {pages.map(page => <button type="button" key={page} disabled={busy} onClick={() => open(rows.find(row => row.page === page)!.source_id, page)}>查看原件第 {page} 页<ArrowUpRight size={16} /></button>)}
      </details>;
    })}
  </details>;
}

function CurriculumEvidence({ campus, open, busy }: { campus: CampusData; open: (source: string, page: number) => void; busy: boolean }) {
  const uid = useId();
  const [filter, setFilter] = useState("");
  return <>
    {campus.association_matrix && <MatrixEvidence matrix={campus.association_matrix} label="软件工程" open={open} busy={busy} />}
    {campus.comparison_plans?.map(plan => <section key={plan.source_id}>
      <h4>{plan.major} · {plan.version}级 · {plan.program_type ?? "按原件培养类别"}</h4>
      <p className="research-note">原件声明最低 {plan.minimum_credits} 学分 · {plan.courses.length} 条有代码课程记录。保留原件定位和解析记录；选修清单不作为每名学生的全部修读要求。</p>
      <details className="research-details"><summary>检索对照课程</summary>
        <label htmlFor={`${uid}-${plan.source_id}`}>课程名称或代码<input id={`${uid}-${plan.source_id}`} value={filter} onChange={e => setFilter(e.target.value)} placeholder="输入课程名称或代码" /></label>
        <table><thead><tr><th>课程</th><th>学分 / 学时</th><th>原件</th></tr></thead><tbody>{plan.courses.filter(c => `${c.name} ${c.course_id}`.toLowerCase().includes(filter.trim().toLowerCase())).map(c => <tr key={c.course_id}><td data-label="课程">{c.name}<small>{c.course_id}</small></td><td data-label="学分 / 学时">{c.credits} / {c.hours}</td><td data-label="原件"><button type="button" disabled={busy} onClick={() => open(c.source_id, c.page)}>第 {c.page} 页<ArrowUpRight size={16} /></button></td></tr>)}</tbody></table>
        {!plan.courses.some(c => `${c.name} ${c.course_id}`.toLowerCase().includes(filter.trim().toLowerCase())) && <p>未检到课程，请更换名称或代码。</p>}
      </details>
      {plan.association_matrix && <MatrixEvidence matrix={plan.association_matrix} label={plan.major} open={open} busy={busy} />}
      {!!plan.source_conflicts?.length && <details className="research-details"><summary>原件口径差异与处理</summary>{plan.source_conflicts.map((c, i) => <p key={i}>{c.observation}<button type="button" disabled={busy} onClick={() => open(plan.source_id, c.page)}>核对原件第{c.page}页<ArrowUpRight size={16} /></button></p>)}</details>}
    </section>)}
  </>;
}
