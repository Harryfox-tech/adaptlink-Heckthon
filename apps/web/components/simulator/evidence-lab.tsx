"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowRight, BookOpen, RefreshCw, Send, Lightbulb, FileSearch } from "lucide-react";
import { StudentPageHeader } from "@/components/student/student-page-header";
import { PixelScene } from "@/components/student/pixel-scene";
import styles from "./evidence-lab.module.css";
import { ReportSharing } from "./report-sharing";
import { AcademicPlan, AcademicPlanEditor } from "./academic-plan-editor";
import { useStudentSession } from "@/components/student/student-session-provider";
import { TrainingStudio } from "@/components/student/training-studio";
import { CustomTrainingSpec, defaultTraining, trainingAbilities } from "@/lib/training-design";

type Evidence = { source_id: string; filename?: string; source_location?: Record<string, string | number>; quote: string; locator: { start: number; end: number } };
type Observation = {
  id: string; criterion_id: string; level: number | null; observation: string; limits: string;
  eligibility: string; evidence_refs: Evidence[]; review_required?: boolean; review_note?: string;
};
type Claim = { id: string; statement: string; support_status: string; limits: string; evidence_refs: Evidence[] };
type Session = {
  session_id: string; state_version: number; status: string; task_id: string; scenario_id: string;
  mode: string; title: string; npc_role: string; material: string; materials: { id: string; text: string }[];
  goal?: string; custom_training?: CustomTrainingSpec;
  criteria: Record<string, { label: string; anchors: string[] }>;
  messages: { id: string; speaker: string; text: string }[];
  observations: Observation[]; claims: Claim[]; assistance: string; transfer: boolean;
  action_count: number; action_limit: number; reason_summary: string;
  artifacts?: { id: string; filename: string; status: string; limits: string }[];
  saved_submission?: { type: ActionType; text: string; plan?: AcademicPlan; observation_id?: string };
  submitted_plan?: AcademicPlan;
  checks: { id: string; type: string; result: { schedule_verified?: boolean; conflicts?: string[]; limits?: string } }[];
  reviews?: { id: string; reason: string; outcome: string; explanation: string; limits: string; review_required?: boolean }[];
  report_versions?: { report: { id: string; version: number; stop_reason: string }; observations: Observation[] }[];
  report: null | { id: string; version: number; review_required?: boolean; limits: string; stop_reason: string; next_steps: string[]; criteria: {
    criterion_id: string; label: string; independent_level: number | null; assisted_level: number | null; status: string;
  }[] };
};
type ActionType = "submit_answer" | "ask_question" | "request_hint" | "skip" | "finish" | "transfer_retest" | "request_review" | "submit_plan";
type Pending = { expected_version: number; idempotency_key: string; task_id: string; action: { type: ActionType; text: string; observation_id?: string; plan?: AcademicPlan } };

async function api<T>(path: string, body?: unknown, owner?: string): Promise<T> {
  const response = await fetch("/api/v1/simulator-v2" + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json", ...(owner ? {"X-AdaptLink-Account":owner} : {}) },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : "暂时无法连接训练服务，请保留回答后重试。");
  return data as T;
}

const supportLabels: Record<string, string> = {
  supported: "材料支持", partial: "部分支持", missing: "待补材料", conflicting: "存在矛盾", unverifiable: "暂不能验证", stale: "材料已撤回，待复核",
};

export function EvidenceLab() {
  const {studentId} = useStudentSession();
  const searchParams = useSearchParams();
  const query = searchParams.toString();
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [history, setHistory] = useState<Session[]>([]);
  const [scenario, setScenario] = useState("custom-challenge");
  const [mode, setMode] = useState("training");
  const [customTraining, setCustomTraining] = useState<CustomTrainingSpec>({...defaultTraining});
  const [customSupported, setCustomSupported] = useState(false);
  const [sourceTitle, setSourceTitle] = useState("");
  const currentId = useRef("");
  const [sourceSession, setSourceSession] = useState<string | null>(null);
  const [goal, setGoal] = useState("");
  const [practiceJob, setPracticeJob] = useState("");
  const [preparing, setPreparing] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [worksheet,setWorksheet]=useState({judgment:"",basis:"",action:""});
  const [worksheetAdded,setWorksheetAdded]=useState(false);
  const [reviewTarget, setReviewTarget] = useState("");
  const [reviewReason, setReviewReason] = useState("");
  const [inputMode, setInputMode] = useState<"submit_answer" | "ask_question">("submit_answer");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [selectedSource, setSelectedSource] = useState<Evidence | null>(null);
  const [canRetry, setCanRetry] = useState(false);
  const sourcePanel = useRef<HTMLElement | null>(null);
  const conversationEnd = useRef<HTMLDivElement | null>(null);
  const pending = useRef<Pending | null>(null);
  const createKey = useRef("");
  const sending = useRef(false);
  const terminal = !!session && ["completed", "inconclusive", "cancelled"].includes(session.status);
  const processing = busy || session?.status === "processing";

  useEffect(() => {
    const initialParams = new URLSearchParams(query);
    if (initialParams.get("session") && initialParams.get("session") === currentId.current) return;
    let live = true;
    currentId.current = "";
    setSession(null);
    setPracticeJob("");
    setPreparing(initialParams.has("practiceJob"));
    setError("");
    setText("");
    setFile(null);
    setSelectedSource(null);
    setWorksheet({judgment:"",basis:"",action:""});
    setWorksheetAdded(false);
    setCanRetry(false);
    pending.current = null;
    createKey.current = "";
    async function load() {
      try {
        const capability = await api<{ enabled: boolean; custom_training?: boolean }>("/capabilities");
        if (!live) return;
        setEnabled(capability.enabled);
        setCustomSupported(!!capability.custom_training);
        const saved = capability.enabled ? await api<{ items: Session[] }>("/sessions").catch(() => {if(live)setError("训练记录暂时无法读取，仍可配置任务；开始时会核验保存结果。");return {items:[] as Session[]};}) : {items:[] as Session[]};
        if (!live) return;
        setHistory(saved.items);
        const params = new URLSearchParams(query);
        const sid = params.get("session");
        const job = params.get("practiceJob");
        if (job && !sid) {
          const response = await fetch("/api/v1/recommendations/practice?" + new URLSearchParams({job_id:job,student_id:studentId}),{cache:"no-store"});
          if (!live) return;
          if (!response.ok) throw Error(response.status === 404 ? "岗位已下架，请重新选择。" : "暂时无法读取岗位训练配置。");
          const plan = await response.json();
          if (!live) return;
          if (!plan.training) { window.location.replace(plan.url); return; }
          setPracticeJob(job);
          setCustomTraining(plan.training);
          setGoal(plan.goal);
          setMode("diagnosis");
          setScenario("custom-challenge");
          setSourceSession(null);
          setSourceTitle("");
          return;
        }
        const scenarioParam = params.get("scenario");
        setScenario(scenarioParam && ["job-project-defense", "academic-team-plan", "custom-challenge"].includes(scenarioParam) ? scenarioParam : "custom-challenge");
        const modeParam = params.get("mode");
        if (modeParam && ["diagnosis", "training", "evidence_defense"].includes(modeParam)) setMode(modeParam);
        setGoal((params.get("goal") ?? "").slice(0, 1000));
        setSourceSession(params.get("source"));
        const focusParam=params.get("focus");
        if (focusParam && trainingAbilities.some(item=>item.id===focusParam)) setCustomTraining({...defaultTraining,focus:[focusParam as CustomTrainingSpec["focus"][number]]});
        const source=params.get("source");
        if(source && capability.enabled) {
          const original=saved.items.find(item=>item.session_id===source) ?? await api<Session>("/sessions/"+encodeURIComponent(source));
          if(live){setSourceTitle(original.title);if(original.custom_training)setCustomTraining({...original.custom_training,...(focusParam && original.custom_training.focus.some(id=>id===focusParam) ? {focus:original.custom_training.focus.filter(id=>id===focusParam)} : {}),title:(original.title.slice(0,72)+" · 再练一次").slice(0,80)});}
        } else if(live) setSourceTitle("");
        if (sid && capability.enabled) {
          const current = await api<Session>("/sessions/" + encodeURIComponent(sid));
          if (live) {currentId.current=current.session_id;setSession(current);}
        }
      } catch (e) { if (live) setError(e instanceof Error ? e.message : "加载失败"); }
    }
    void load().finally(() => { if(live) setPreparing(false); });
    return () => { live = false; };
  }, [query, studentId]);

  useEffect(() => {
    if (!session || session.status !== "processing") return;
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const current = await api<Session>("/sessions/" + session!.session_id);
        if (!live) return;
        setSession(current);
        if (current.status !== "processing") {
          if (current.status !== "failed_retryable") { setText(""); pending.current = null; setCanRetry(false); }
          return;
        }
      } catch (e) { if (live) setError(e instanceof Error ? e.message : "恢复连接失败"); }
      if (live) timer = setTimeout(poll, 2000);
    }
    timer = setTimeout(poll, 1200);
    return () => { live = false; clearTimeout(timer); };
  }, [session?.session_id, session?.status]);

  useEffect(() => {
    if (selectedSource) sourcePanel.current?.scrollIntoView({ block: "center", behavior: "instant" });
  }, [selectedSource]);

  useEffect(() => {
    if (session?.status !== "failed_retryable" || !session.saved_submission) return;
    const saved = session.saved_submission;
    if (saved.type === "submit_answer" || saved.type === "ask_question") {
      setText(current => current || saved.text);
      setInputMode(saved.type);
    }
    if (saved.type === "request_review") { setReviewReason(current => current || saved.text); setReviewTarget(saved.observation_id ?? ""); }
  }, [session?.session_id, session?.status, session?.saved_submission]);

  useEffect(() => { conversationEnd.current?.scrollIntoView({ block: "nearest", behavior: "instant" }); }, [session?.messages.length]);

  function remember(current: Session) {
    if(currentId.current !== current.session_id){setFile(null);setWorksheet({judgment:"",basis:"",action:""});setWorksheetAdded(false);setCanRetry(false);}
    currentId.current=current.session_id;
    setSession(current);
    window.history.replaceState(null, "", "?session=" + encodeURIComponent(current.session_id));
  }

  async function start() {
    if (sending.current) return;
    sending.current = true; setBusy(true); setError("");
    if (!createKey.current) createKey.current = crypto.randomUUID();
    try {
      const current = await api<Session>("/sessions", { scenario_id: scenario, mode, goal, idempotency_key: createKey.current, source_session_id: sourceSession, ...(scenario === "custom-challenge" ? {custom_training:customTraining,practice_job_id:practiceJob || undefined} : {}) }, studentId);
      remember(current); createKey.current = ""; setText(""); pending.current = null;
    } catch (e) { setError(e instanceof Error ? e.message : "创建失败"); }
    finally { sending.current = false; setBusy(false); }
  }

  async function submit(type: ActionType, retry = false, plan?: AcademicPlan) {
    if (!session || sending.current || (session.status === "processing" && !retry)) return;
    sending.current = true; setBusy(true); setError("");
    const body = retry && pending.current ? pending.current : {
      expected_version: session.state_version, idempotency_key: crypto.randomUUID(), task_id: session.task_id,
      action: { type, text: type === "request_review" ? reviewReason : ["submit_answer", "ask_question"].includes(type) ? text : "",
        ...(type === "request_review" ? { observation_id: reviewTarget } : {}), ...(type === "submit_plan" ? { plan } : {}) },
    };
    pending.current = body;
    try {
      await api("/sessions/" + session.session_id + "/actions", body);
      const current = await api<Session>("/sessions/" + session.session_id);
      setSession(current); setCanRetry(false);
      if (current.status === "failed_retryable") setError("本次评估未完成，回答已记录。你可以重新提交，或结束并查看已有观察。");
      else if (current.status !== "processing") { setText(""); pending.current = null; }
    } catch (e) {
      setError(e instanceof Error ? e.message : "提交失败"); setCanRetry(true);
      try { setSession(await api<Session>("/sessions/" + session.session_id)); } catch { /* Keep typed answer. */ }
    } finally { sending.current = false; setBusy(false); }
  }

  async function control(action: "cancel" | "recover") {
    if (!session || busy) return;
    setBusy(true); setError("");
    try { setSession(await api<Session>("/sessions/" + session.session_id + "/" + action, { expected_version: session.state_version })); }
    catch (e) { setError(e instanceof Error ? e.message : "操作未完成"); }
    finally { setBusy(false); }
  }

  async function upload() {
    if (!session || !file || processing) return;
    setBusy(true); setError("");
    try {
      const data = new FormData();
      data.append("file", file); data.append("expected_version", String(session.state_version));
      const response = await fetch("/api/v1/simulator-v2/sessions/" + session.session_id + "/artifacts", { method: "POST", body: data });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === "string" ? result.detail : "材料保存失败，请重试");
      setSession(result); setFile(null);
    } catch (e) { setError(e instanceof Error ? e.message : "上传失败"); }
    finally { setBusy(false); }
  }

  async function revoke(artifactId: string) {
    if (!session || processing) return;
    setBusy(true); setError("");
    try {
      setSession(await api<Session>("/sessions/" + session.session_id + "/artifacts/" + artifactId + "/revoke", { expected_version: session.state_version }));
      setSelectedSource(null);
    } catch (e) { setError(e instanceof Error ? e.message : "撤回失败"); }
    finally { setBusy(false); }
  }

  function evidenceButtons(refs: Evidence[]) {
    return refs.map((ref, i) => <button className={styles.evidence} key={ref.source_id + i} onClick={() => setSelectedSource(ref)}>{ref.filename ? ref.filename + " · " : ""}查看依据：“{ref.quote.length > 36 ? ref.quote.slice(0, 36) + "…" : ref.quote}”</button>);
  }

  const sourceText = selectedSource && session
    ? session.messages.find(m => m.id === selectedSource.source_id)?.text ?? session.materials.find(m => m.id === selectedSource.source_id)?.text
    : null;

  return <div className={styles.lab}>
    <StudentPageHeader title="能力训练室" description="你的目标、你的材料、你的练习方式。在具体行动中探索能力，让每次尝试都有依据。" image="career">
      <Link className="student-secondary" href="/student/profile">探索能力看板</Link>
    </StudentPageHeader>
    {error && <div className={styles.error} role="alert"><p>{error}</p>{canRetry && <button className="student-secondary" disabled={busy} onClick={() => void submit(inputMode, true)}>重试刚才的提交</button>}</div>}
    {enabled === null && !error && <p role="status">正在读取训练记录…</p>}
    {enabled === false && <div className={styles.error} role="status"><p>训练服务尚未启用。可以先设计任务、保存本机草稿，已有剧情练习仍可使用。</p><Link className="student-secondary" href="/student/simulators/job">进入剧情练习</Link></div>}
    {preparing && <p role="status">正在核对岗位要求与练习记录…</p>}
    {enabled !== null && !session && !preparing && <>
      <div className={styles.setupSwitch} aria-label="任务来源"><button type="button" aria-pressed={scenario==="custom-challenge"} onClick={()=>{setScenario("custom-challenge");createKey.current="";}}>我来定制</button><button type="button" aria-pressed={scenario!=="custom-challenge"} onClick={()=>{setScenario("job-project-defense");createKey.current="";}}>教学挑战</button></div>
      {scenario === "custom-challenge" ? <TrainingStudio jobPractice={!!practiceJob} goal={goal} setGoal={value=>{setGoal(value);createKey.current="";}} config={customTraining} setConfig={value=>{setCustomTraining(value);createKey.current="";}} mode={mode} setMode={value=>{setMode(value);createKey.current="";}} onStart={()=>void start()} busy={busy} enabled={!!enabled} customSupported={customSupported} sourceTitle={sourceTitle}/> : <>
      <section className={styles.setup} aria-labelledby="setup-title">
        <h2 id="setup-title">今天想练什么？</h2>
        <div className={styles.fields}>
          <label>训练情境<select value={scenario} onChange={e => { setScenario(e.target.value); createKey.current = ""; }}><option value="job-project-defense">求职 · 项目经历答辩</option><option value="academic-team-plan">学业 · 小组课题推进</option></select></label>
          <label>这次的目标<select value={mode} onChange={e => { setMode(e.target.value); createKey.current = ""; }}><option value="diagnosis">先诊断，看看独立表现</option><option value="training">边练边学，及时看反馈</option><option value="evidence_defense">检查声明与证据的关系</option></select></label>
        </div>
        <label className={styles.goal}>特别想解决的问题（选填）<input maxLength={1000} value={goal} onChange={e => { setGoal(e.target.value); createKey.current = ""; }} placeholder="例如：不知道项目成果该怎样证明" /></label>
        <p className={styles.muted}>从合成教学材料开始，每次最多 8 个行动。没有观察到的能力会保留为空，不强行评分。</p>
        <button className="student-primary" disabled={busy || !enabled} onClick={() => void start()}>开始这次训练 <ArrowRight size={17} /></button>
      </section>
      </>}
      {!!history.length && <section className={styles.history}><h2>接着上次练</h2>{history.map(item => <button key={item.session_id} onClick={() => { remember(item); setError(""); }}><span>{item.title}</span><span>{item.report ? "查看报告" : item.status === "cancelled" ? "已结束" : "继续训练"} <ArrowRight size={16} /></span></button>)}</section>}
    </>}
    {session && <>
      <div className={styles.toolbar}><span>{session.title} · 已进行 {session.action_count}/{session.action_limit} 个行动</span><button className="student-secondary" disabled={processing} onClick={() => { currentId.current="";setSession(null); setSelectedSource(null); setError(""); setCanRetry(false); window.history.replaceState(null, "", window.location.pathname); void api<{ items: Session[] }>("/sessions").then(r => setHistory(r.items)).catch(() => {}); }}>设计另一场训练</button></div>
      {session.custom_training && <details className={styles.contract}><summary>查看本次训练配置</summary><p>目标：{session.goal}</p><p>重点：{Object.values(session.criteria).map(c=>c.label).join("、")} · 最多 {session.action_limit} 个行动</p><p>情境：{session.custom_training.brief||"按训练目标展开"}</p><p>约束：{session.custom_training.constraints||"未额外指定，缺失条件可在对话中澄清"}</p></details>}
      <div className={styles.layout}>
        <section className={styles.conversation} aria-label="训练对话">
          <PixelScene compact npcName={session.npc_role} npcAction={processing ? "thinking" : terminal ? "idle" : "speaking"} playerAction={text ? "typing" : terminal ? "idle" : "listening"} message={session.status === "processing" ? "正在核对表现与依据，提交已保存。" : busy ? "正在提交，请等待保存确认。" : session.reason_summary} />
          <div className={styles.messages} aria-live="polite" aria-relevant="additions">
            {session.messages.map(m => <article id={"source-" + m.id} key={m.id} className={m.speaker === "student" ? styles.student : styles.message}><strong>{m.speaker === "student" ? "你" : m.speaker === "coach" ? "训练教练" : session.npc_role}</strong><p>{m.text}</p></article>)}
            <div ref={conversationEnd} />
          </div>
          {session.status === "failed_retryable" && <p className={styles.error} role="status">这次评估没有完成。已保存原始提交，不生成替代分数；可重新回答或结束本次训练。</p>}
          {processing && <div className={styles.processing} role="status"><RefreshCw size={17} />{session.status === "processing" ? "提交已保存，正在处理。稍后可从训练记录回来。" : "正在提交，请等待保存确认。"}</div>}
          {!terminal && !session.report && <div className={styles.composer}>
            <div className={styles.modeSwitch}><button aria-pressed={inputMode === "submit_answer"} disabled={processing} onClick={() => setInputMode("submit_answer")}>我的回答</button><button aria-pressed={inputMode === "ask_question"} disabled={processing} onClick={() => setInputMode("ask_question")}>先澄清问题</button></div>
            <label htmlFor="training-answer" className={styles.muted}>{inputMode === "submit_answer" ? "写下你的判断、计算或具体做法" : "说说你想确认的任务条件"}</label>
            {inputMode === "submit_answer" && <details key={session.task_id} className={styles.worksheet}><summary aria-disabled={processing} onClick={event=>{if(processing)event.preventDefault();}}>打开我的作答工作纸</summary><div><p className={styles.muted}>用自己的话拆开写，再合并到回答。这里只整理你输入的内容。</p>{[{id:"judgment",label:"我的判断",placeholder:"我目前认为…"},{id:"basis",label:"我的依据",placeholder:"这个判断基于…还缺少…"},{id:"action",label:"具体行动",placeholder:"我准备先做…怎样检验…"}].map(field=><label key={field.id}>{field.label}<textarea rows={2} maxLength={3000} disabled={processing} value={worksheet[field.id as keyof typeof worksheet]} onChange={e=>{setWorksheet({...worksheet,[field.id]:e.target.value});setWorksheetAdded(false);}} placeholder={field.placeholder}/></label>)}<button type="button" disabled={processing||worksheetAdded||!Object.values(worksheet).some(value=>value.trim())} onClick={()=>{const content=Object.entries(worksheet).filter(([,value])=>value.trim()).map(([key,value])=>({judgment:"我的判断",basis:"我的依据",action:"具体行动"}[key]+"："+value.trim())).join("\n");setText(current=>(current.trim()?current.trim()+"\n":"")+content);setWorksheetAdded(true);}}>合并到我的回答</button></div></details>}
            <textarea id="training-answer" value={text} maxLength={12000} disabled={processing} onChange={e => setText(e.target.value)} onKeyDown={e => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && text.trim() && !processing && !e.nativeEvent.isComposing) { e.preventDefault(); void submit(inputMode); } }} rows={5} placeholder="可以简洁回答，重点是依据和做法。" />
            <div className={styles.actions}><button className="student-primary" disabled={processing || !text.trim()} onClick={() => void submit(inputMode)}><Send size={16} />{inputMode === "submit_answer" ? "提交回答" : "询问条件"}</button><button className="student-secondary" disabled={processing} onClick={() => void submit("request_hint")}><Lightbulb size={16} />给我一点提示</button></div>
            <p className={styles.muted}>{session.assistance !== "none" ? "本题后续表现会标记为得到过帮助。新题复测会重新记录独立表现。" : "独立作答会保留为基线；请求提示后会明确标记辅助。"} 支持 Ctrl / ⌘ + Enter 提交。</p>
            {session.scenario_id === "academic-team-plan" && <AcademicPlanEditor key={session.task_id} transfer={session.transfer} busy={!!processing} initial={session.saved_submission?.plan ?? session.submitted_plan} onSubmit={plan => void submit("submit_plan", false, plan)} />}
            <div className={styles.secondaryActions}><button disabled={processing || session.transfer} onClick={() => void submit("transfer_retest")}>换新题独立复测</button><button disabled={processing} onClick={() => void submit("finish")}>结束并看已有观察</button></div>
          </div>}
          {session.status === "processing" && <div className={styles.secondaryActions}><button disabled={busy} onClick={() => void control("recover")}>长时间未响应？尝试恢复</button><button disabled={busy} onClick={() => void control("cancel")}>取消本次训练</button></div>}
        </section>
        <aside className={styles.materials} aria-label="任务材料和能力目标">
          <div><h2><BookOpen size={18} />任务材料</h2><p className={styles.materialText}>{session.material}</p></div>
          <div className={styles.upload}><h2>我的证据材料</h2><p className={styles.muted}>材料仅用于本次训练，不会自动分享给企业或学校。支持文本 PDF、DOCX、CSV、文字和代码，每份最多 10 MB。</p>
            {!terminal && <><label htmlFor="evidence-file">选择与声明相关的文件</label><input id="evidence-file" type="file" accept=".pdf,.docx,.csv,.txt,.md,.py,.js,.ts,.tsx,.java,.sql,.json" disabled={processing} onChange={e => setFile(e.target.files?.[0] ?? null)} /><button className="student-secondary" disabled={processing || !file} onClick={() => void upload()}>保存材料并用于下一轮</button></>}
            {(session.artifacts ?? []).map(a => <article key={a.id}><strong>{a.filename}</strong><p className={styles.muted}>{a.status === "revoked" ? "已撤回，相关判断不再作为有效依据" : a.limits}</p>{a.status === "active" && <button disabled={processing} onClick={() => void revoke(a.id)}>撤回这份材料</button>}</article>)}
          </div>
          <div><h2>本次观察什么</h2>{Object.entries(session.criteria).map(([id, c]) => <details key={id}><summary>{c.label}</summary><p>{c.anchors[2]}</p></details>)}<p className={styles.muted}>依据实际表现作判断，不按字数打分。诊断结果在结束后展开。</p></div>
          {(session.checks ?? []).filter(check => check.type === "student_schedule").map(check => <section key={check.id}><h2>计划核对</h2><p>{check.result.schedule_verified ? "已填写的工时、时间窗口与依赖核对通过" : "计划还有待解决的条件"}</p><ul>{check.result.conflicts?.map(issue => <li key={issue}>{issue}</li>)}</ul><p className={styles.muted}>{check.result.limits}</p></section>)}
          {(!!session.claims.length || !!session.observations.length) && !session.report && <div><h2><FileSearch size={18} />训练中的发现</h2>{session.observations.filter(o => !o.review_required).slice(-3).map(o => <article key={o.id}><p>{o.observation}</p>{evidenceButtons(o.evidence_refs)}</article>)}</div>}
          {selectedSource && <section ref={sourcePanel} className={styles.source} aria-label="原文依据"><h2>回到原文</h2>{selectedSource.filename && <p className={styles.muted}>{selectedSource.filename} · {Object.entries(selectedSource.source_location ?? {}).filter(([k]) => !["type", "value"].includes(k)).map(([k, v]) => `${({ page: "页", paragraph: "段", row: "行", column: "列", line: "行", table: "表" } as Record<string,string>)[k] ?? k} ${v}`).join("，")}</p>}{sourceText ? <p>{Array.from(sourceText).slice(0, selectedSource.locator.start).join("")}<mark>{Array.from(sourceText).slice(selectedSource.locator.start, selectedSource.locator.end).join("")}</mark>{Array.from(sourceText).slice(selectedSource.locator.end).join("")}</p> : <blockquote>{selectedSource.quote}</blockquote>}<button onClick={() => setSelectedSource(null)}>收起原文</button></section>}
        </aside>
      </div>
      {session.report && <section className={styles.report} aria-labelledby="report-title">
        <h2 id="report-title">这次看到了什么</h2>{session.report.review_required && <p role="status" className={styles.error}>部分判断需要复核，已移出有效等级。请查看具体依据与核对说明。</p>}<p className={styles.muted}>{session.report.limits}</p>
        <div className={styles.reportCriteria}>{session.report.criteria.map(c => <article key={c.criterion_id}><h3>{c.label}</h3><p>独立表现：{c.independent_level === null ? "尚未观察到" : "等级 " + c.independent_level}</p>{c.assisted_level !== null && <p>辅助表现：等级 {c.assisted_level}</p>}{session.observations.filter(o => o.criterion_id === c.criterion_id).map(o => <div key={o.id}><p>{o.observation}</p><small>{o.review_required ? "需要复核 · " : ""}{o.eligibility === "assisted_observation" ? "得到过帮助" : "独立作答"}{o.limits ? " · " + o.limits : ""}</small>{o.review_note && <p>核对说明：{o.review_note}</p>}{evidenceButtons(o.evidence_refs)}</div>)}</article>)}</div>
        {!!session.claims.length && <div className={styles.claims}><h3>声明与证据</h3>{session.claims.map(c => <article key={c.id}><strong>{supportLabels[c.support_status] ?? c.support_status}</strong><p>{c.statement}</p><small>{c.limits}</small>{evidenceButtons(c.evidence_refs)}</article>)}</div>}
        <h3>接下来可以做</h3><ul>{session.report.next_steps.map(step => <li key={step}>{step}</li>)}</ul>
        <details><summary>报告版本与复核 · 当前第 {session.report.version} 版</summary>
          {(session.report_versions ?? []).map(version => <details key={version.report.id}><summary>第 {version.report.version} 版 · {version.report.stop_reason}</summary>
            <p className={styles.muted}>历史版本，仅用于追溯；当前判断以最新报告为准。</p>
            {version.observations.map(o => <article key={o.id}><p>{o.observation}</p>{o.review_required && <p>原依据已失效</p>}{evidenceButtons(o.evidence_refs)}</article>)}
          </details>)}
          {(session.reviews ?? []).map(review => <article key={review.id}><p>申请理由：{review.reason}</p><strong>{({ confirmed: "维持原判断", revised: "已修订判断", unresolved: "仍待核实" } as Record<string,string>)[review.outcome]}</strong><p>{review.explanation}</p><p className={styles.muted}>{review.limits}{review.review_required ? " · 复核依据已失效" : ""}</p></article>)}
          <p className={styles.muted}>这里会由模型重新核对原文与量规，并保留前后版本。复核理由不算新的作答，也不代表人工审核。</p>
          <label className={styles.goal}>需要复核的判断<select value={reviewTarget} disabled={processing} onChange={e => setReviewTarget(e.target.value)}><option value="">请选择一项判断</option>{session.observations.map(o => <option key={o.id} value={o.id}>{o.observation}</option>)}{session.claims.map(c => <option key={c.id} value={c.id}>声明：{c.statement}</option>)}</select></label>
          <label className={styles.goal}>复核理由<textarea value={reviewReason} disabled={processing} maxLength={3000} rows={3} onChange={e => setReviewReason(e.target.value)} placeholder="指出哪处原文被误读，以及你希望核对的判断。" /></label>
          <button className="student-secondary" disabled={processing || !reviewTarget || !reviewReason.trim()} onClick={() => void submit("request_review")}>提交复核申请</button>
        </details>
        <ReportSharing sessionId={session.session_id} version={session.state_version} disabled={processing || !!session.report.review_required} />
      </section>}
    </>}
  </div>;
}
