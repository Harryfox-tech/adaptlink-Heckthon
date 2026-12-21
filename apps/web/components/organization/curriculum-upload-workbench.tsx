"use client";
import { useEffect, useId, useState } from "react";
import { Upload, LoaderCircle, ArrowUpRight } from "lucide-react";
import { researchApi, type ResearchMeta } from "@/lib/research";
import { WorkspaceNotice } from "./workspace-feedback";
import { SidePanel } from "./workspace-controls";

type ExtractedCourse = { course_id: string; original_course_id?: string | null; name: string; credits: number; hours: number; theory_hours: number | null; experiment_hours: number | null; practice_hours: number | null; page: number; locator_kind: string; quote: string; normalization_note?: string };
type ImportJob = { id: string; filename: string; status: string; page_count: number; completed_pages: number; error: string | null; confirmed_catalog?: ResearchMeta | null; draft: null | { metadata: { institution?: string; major?: string; version?: number; program_type?: string }; courses: ExtractedCourse[]; unresolved: { name: string; page: number; issues: string[] }[]; issues: string[]; notice: string } };

export function CurriculumUploadWorkbench({ meta, onStarted }: { meta: ResearchMeta | null | undefined; onStarted: () => Promise<void> }) {
  const uid = useId();
  const [file, setFile] = useState<File | null>(null);
  const [job, setJob] = useState<ImportJob | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [source, setSource] = useState("");
  const [institution, setInstitution] = useState("");
  const [major, setMajor] = useState("");
  const [version, setVersion] = useState("");
  const [track, setTrack] = useState("");
  const [profile, setProfile] = useState("");
  const [goal, setGoal] = useState("根据本次培养方案与关联需求，分析技能、方向、规模的证据与差距，提出具体课程/学时、分流、招生反馈、验证和风险方案；不编造缺失数据或能力就业提升。");
  const processing = job?.status === "queued" || job?.status === "running";
  useEffect(() => {
    const saved = new URL(window.location.href).searchParams.get("curriculum_import");
    if (saved) void researchApi<ImportJob>(`/curricula/imports/${encodeURIComponent(saved)}`).then(setJob).catch(e => setError(e instanceof Error ? e.message : "导入任务读取失败"));
  }, []);
  useEffect(() => {
    if (!processing || !job) return;
    const controller = new AbortController();
    const timer = window.setInterval(() => { void researchApi<ImportJob>(`/curricula/imports/${job.id}`, { signal: controller.signal }).then(setJob).catch(e => { if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "读取进度未完成，请刷新继续"); }); }, 2500);
    return () => { controller.abort(); window.clearInterval(timer); };
  }, [processing, job?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!job?.draft) return;
    const m = job.confirmed_catalog ? { institution: job.confirmed_catalog.institution, ...job.confirmed_catalog.plans[0] } : job.draft.metadata;
    setInstitution(m.institution ?? ""); setMajor(m.major ?? ""); setVersion(m.version ? String(m.version) : ""); setTrack(m.program_type ?? "");
    if (job.confirmed_catalog) setProfile(job.confirmed_catalog.plans[0].market_profile_ids?.[0] ?? "");
  }, [job?.draft, job?.confirmed_catalog]);
  async function act(task: () => Promise<void>) { setBusy(true); setError(""); try { await task(); } catch (e) { setError(e instanceof Error ? e.message : "操作未完成，请重试"); } finally { setBusy(false); } }
  return <section className="planning-form" aria-label="上传原始培养方案">
    <h4>上传培养方案，开始新的分析</h4><p>上传学校原始PDF或DOCX。平台自动提取课程、学分、学时和来源，确认识别结果后生成本次分析，无需准备专用资料包。</p><p className="research-note">支持带文字层的PDF和可编辑DOCX，单份最多15MB、80页。扫描图片请先提供文字版。</p>
    {error && <WorkspaceNotice tone="error">{error}</WorkspaceNotice>}
    <form className="research-filters" onSubmit={e => { e.preventDefault(); if (!file) return; void act(async () => { const body = new FormData(); body.set("file", file); const next = await researchApi<ImportJob>("/curricula/imports", { method: "POST", body }); setJob(next); const url = new URL(window.location.href); url.searchParams.set("curriculum_import", next.id); window.history.replaceState(null, "", url); }); }}>
      <label htmlFor={`${uid}-file`}>培养方案原件<input id={`${uid}-file`} type="file" accept=".pdf,.docx" disabled={busy || processing} onChange={e => setFile(e.target.files?.[0] ?? null)} /></label>
      <button className="research-primary" type="submit" disabled={!file || busy || processing}><Upload size={16} />上传并自动识别</button>
    </form>
    {processing && <p role="status"><LoaderCircle size={16} className="animate-spin" /> 正在识别 {job?.filename} · 已保存 {job?.completed_pages}/{job?.page_count} 页或节</p>}
    {job && ["failed", "interrupted", "queued"].includes(job.status) && <WorkspaceNotice tone={job.status === "queued" ? "info" : "error"}>{job.error ?? (job.status === "queued" ? "任务已保存，等待识别；长时间未开始可重新安排。" : "识别中断，已完成页保留。宕机前的任务可能仍在后台运行。 ")}<button type="button" disabled={busy} onClick={() => void act(async () => { setJob(await researchApi<ImportJob>(`/curricula/imports/${job.id}/resume`, { method: "POST" })); })}>{job.status === "queued" ? "重新安排识别" : "继续识别"}</button></WorkspaceNotice>}
    {job?.draft && ["needs_confirmation", "committed"].includes(job.status) && <>
      {job.status === "committed" && <WorkspaceNotice tone="info">此原件已识别并保存。可沿用已确认范围继续分析，或在“生成与修订”的已保存任务中查看结果。</WorkspaceNotice>}
      <h5>核对本次识别结果</h5><p>{job.draft.courses.length} 门课程已识别学分与总学时；{job.draft.unresolved.length} 行待核对。{job.draft.courses.some(c => c.theory_hours === null || c.experiment_hours === null || c.practice_hours === null) ? "未列明的分项保持缺失，可分析内容与考核，暂不计算学时结构变化。" : "请回看原文核对学时列顺序与含义。"}</p>
      <div className="research-filters"><label htmlFor={`${uid}-institution`}>学校<input id={`${uid}-institution`} disabled={job.status === "committed"} value={institution} onChange={e => setInstitution(e.target.value)} /></label><label htmlFor={`${uid}-major`}>专业<input id={`${uid}-major`} disabled={job.status === "committed"} value={major} onChange={e => setMajor(e.target.value)} /></label><label htmlFor={`${uid}-version`}>适用年级<input id={`${uid}-version`} disabled={job.status === "committed"} type="number" min="1990" max="2100" value={version} onChange={e => setVersion(e.target.value)} /></label><label htmlFor={`${uid}-track`}>培养类别<input id={`${uid}-track`} disabled={job.status === "committed"} value={track} onChange={e => setTrack(e.target.value)} placeholder="例如普通本科；以原件为准" /></label></div>
      <details className="research-details"><summary>核对课程与原文</summary><table className="curriculum-import-table"><caption>总学时 / 理论 / 实验 / 实践；“未列明”保留原件缺失，不等于0</caption><thead><tr><th>课程</th><th>学分</th><th>各项学时</th><th>来源</th></tr></thead><tbody>{job.draft.courses.map(c => <tr key={c.course_id}><th scope="row">{c.name}</th><td data-label="学分">{c.credits}</td><td data-label="各项学时">{c.hours} / {c.theory_hours ?? "未列明"} / {c.experiment_hours ?? "未列明"} / {c.practice_hours ?? "未列明"}{c.normalization_note && <p className="research-note">{c.normalization_note}</p>}</td><td data-label="来源"><button type="button" disabled={busy} onClick={() => void act(async () => { const page = await researchApi<{ text: string }>(`/curricula/imports/${job.id}/pages/${c.page}`); setSource(`${c.locator_kind === "physical_page" ? "原件页" : "逻辑节"} ${c.page}\n\n课程摘录：${c.quote}\n\n整页/节原文：\n${page.text}`); })}>查看原文<ArrowUpRight size={14} /></button></td></tr>)}</tbody></table></details>
      {(job.draft.issues.length > 0 || job.draft.unresolved.length > 0) && <details className="research-details"><summary>识别疑点与未纳入精确调整的行</summary>{job.draft.issues.map((issue, i) => <p key={i}>{issue}</p>)}{job.draft.unresolved.map((row, i) => <p key={i}>{row.name} · 页/节{row.page} · {row.issues.join("；")}</p>)}</details>}
      <label className="planning-goal" htmlFor={`${uid}-profile`}>关联的岗位需求<select id={`${uid}-profile`} disabled={job.status === "committed"} value={profile} onChange={e => setProfile(e.target.value)}><option value="">请选择与本次目标相关的需求范围</option>{meta?.market_profiles?.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}</select></label>
      <p className="research-note">仅使用所选专项，不代表本专业全部就业方向。{!meta && "当前账号尚未导入岗位需求，培养方案可先识别；分析前需补充相关需求资料。"}</p>
      <label className="planning-goal" htmlFor={`${uid}-goal`}>希望解决的问题<textarea id={`${uid}-goal`} value={goal} maxLength={600} onChange={e => setGoal(e.target.value)} /></label>
      <button type="button" className="research-primary" disabled={busy || !meta || !profile || institution.length < 2 || major.length < 2 || !version || track.length < 2 || job.draft.courses.length < 2} onClick={() => void act(async () => {
        if (!meta) return;
        const saved = await researchApi<{ catalog: ResearchMeta }>(`/curricula/imports/${job.id}/confirm`, { method: "POST", body: JSON.stringify({ institution, major, version: Number(version), program_type: track, demand_digest: meta.digest, market_profile: profile }) });
        const plan = saved.catalog.plans[0];
        const effectiveProfile = plan.market_profile_ids?.[0] ?? profile;
        const year = new Date().getFullYear();
        const payload = { digest: saved.catalog.digest, scope: { start_year: Math.max(saved.catalog.market.start_year, year - 3), end_year: Math.min(saved.catalog.market.end_year, year - 1), market_profile: effectiveProfile }, request: { major: plan.major, version: plan.version, source_id: plan.source_id, market_profile: effectiveProfile, goal, decision_year: year, max_iterations: 3, max_lab_conversion: plan.structural_adjustments_allowed === false ? 0 : 0.5 } };
        const signature = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(JSON.stringify(payload))))).map(b => b.toString(16).padStart(2, "0")).join("").slice(0, 16);
        const result = await researchApi<{ id: string }>("/planning/runs", { method: "POST", body: JSON.stringify({ ...payload, request_key: "uploaded-" + job.id + "-" + signature }) });
        const url = new URL(window.location.href); url.searchParams.delete("curriculum_import"); url.searchParams.set("research", "planning"); url.searchParams.set("run", result.id); window.history.replaceState(null, "", url); setJob(null); await onStarted();
      })}>确认原件范围并开始分析</button>
    </>}
    <SidePanel open={!!source} title="培养方案原文" onClose={() => setSource("")}><pre className="research-source-text">{source}</pre></SidePanel>
  </section>;
}
