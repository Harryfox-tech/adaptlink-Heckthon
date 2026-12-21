"use client";

import { useEffect, useRef, useState } from "react";
import { researchApi, type ResearchScope, type SkillDecision, type SkillFocus } from "@/lib/research";
import { SkillFeedbackForm, type SkillReview } from "./skill-feedback-form";

type Mention = { id: string; term: string; excerpt: string; status: string };
type SkillMetrics = { n: number; methods: Record<"pair" | "released", { hits_at_3: number; mrr: number }> };
type Inference = {
  status: "trained" | "insufficient_data" | "no_anchor" | "no_supported_anchor";
  suggestions: { id: string; score: number; support: number; anchors: { id: string; contribution: number; rank_without: number }[] }[];
  years?: number[]; n?: number; training_id?: string; mode?: "pooled" | "role";
  anchors?: string[]; rank_policy?: "joint" | "guarded";
  folds?: { year: number; results: Partial<Record<"pooled" | "role", SkillMetrics>> }[];
  source?: "pretrained" | "adapted" | "local";
  seed_assessment?: { year: number; n: number; hits_at_3: number; pair_hits_at_3: number } | null;
  local_adaptation?: { status: string; holdout_year?: number; n?: number; base_hits_at_3?: number; adapted_hits_at_3?: number };
  review_candidates?: string[]; review?: SkillReview; review_unavailable?: boolean;
  feedback_learning?: { status: "unavailable" } | { status: "collecting" | "baseline" | "active"; train_n: number; validation_n: number;
    minimum_train: number; minimum_validation: number; baseline_accuracy?: number; candidate_accuracy?: number; model_id?: string; published?: boolean };
};
const percent = (value: number) => (value * 100).toFixed(1) + "%";

export function JobSkillAnalysis({ digest, scope, priority = [], open, onPlan }: {
  digest?: string; scope?: ResearchScope; priority?: SkillDecision["course_priorities"];
  open?: (source: string, page: number) => void; onPlan?: (focus?: SkillFocus[]) => void;
}) {
  const [profileChoice, setProfile] = useState("digital");
  const profile = scope?.market_profile ?? profileChoice;
  const [skills, setSkills] = useState<SkillFocus[]>([]);
  const labels = new Map(skills.map(s => [s.id, s.label]));
  const [description, setDescription] = useState("");
  const [mentions, setMentions] = useState<Mention[] | null>(null);
  const [inference, setInference] = useState<Inference | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => () => request.current?.abort(), []);

  function clearResults() {
    setMentions(null);
    setInference(null);
    setError("");
  }

  return <details className="research-details" open={scope ? undefined : true}><summary>岗位技能识别与联合推断</summary>
      <form className="research-skill-input" onSubmit={async e => {
        e.preventDefault();
        if (busy || !description.trim()) return;
        const controller = new AbortController();
        request.current = controller;
        setBusy(true);
        clearResults();
        try {
          const response = await researchApi<{mentions: Mention[]; inference: Inference; skills: SkillFocus[]}>("/job-skills", { method: "POST", signal: controller.signal,
            body: JSON.stringify({digest, market_profile: profile, scope, description, review: true}) });
          if (!controller.signal.aborted) { setMentions(response.mentions); setInference(response.inference); setSkills(response.skills); }
        } catch (err) { if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "识别失败，可重试。"); }
        finally { if (!controller.signal.aborted) setBusy(false); }
      }}>
        {!scope && <label>岗位专项<select value={profile} disabled={busy} onChange={e => { setProfile(e.target.value); clearResults(); }}>
          <option value="digital">软件与数字技术</option><option value="materials">材料研发、工艺与检测</option>
          <option value="physical">光电、半导体与物理测试</option>
        </select></label>}
        <label>岗位职责和要求<textarea value={description} maxLength={8000} disabled={busy} onChange={e => { setDescription(e.target.value); clearResults(); }} /></label>
        <button className="research-primary" type="submit" disabled={busy || !description.trim()}>{busy ? "分析中…" : (priority.length ? "识别原文、推断技能并对照培养" : "分析岗位技能")}</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {mentions && <div aria-live="polite"><h5>原文中识别到的技能</h5>{mentions.length ? mentions.map(m => {
        const row = priority.find(r => r.id === m.id);
        return <div key={m.id}><p><strong>{labels.get(m.id)}</strong> · {m.status} · 「{m.excerpt}」</p>
          {row ? <p>同范围招聘信息提及率 {percent(row.observed)} · {row.action}
            {row.title_example && <button type="button" onClick={() => open?.(row.title_example!.source_id, row.title_example!.page)}>{row.title_example.name} · 第 {row.title_example.page} 页</button>}
            {row.official[0] && <button type="button" onClick={() => open?.(row.official[0].source_id, row.official[0].page)}>核对毕业要求 · 第 {row.official[0].page} 页</button>}
          </p> : null}</div>;
      }) : "当前岗位专项词表未命中。可核对术语或更换专项。"}</div>}
      {inference && inference.status !== "trained" && <p role="status">{
        { no_anchor: "请补充在原文中提到的技术或技能，以便做联合推断。",
          no_supported_anchor: "当前训练样本对这些技能的支持不足，可调整筛选范围。",
          insufficient_data: "当前范围内含多项技能的完整年度记录不足，可扩大年份或来源范围。" }[inference.status]
      }</p>}
      {inference?.status === "trained" && <div aria-live="polite">
        <h5>模型建议进一步核实的技能</h5>
        <p className="research-note">{inference.source === "adapted" ? "本次采用通过验证的账号适配参数" :
          inference.source === "pretrained" ? "本次采用平台预训练参数" : "本次采用当前资料范围训练参数"} · {inference.years?.join("、")} 年。
          以下是待核实的技能，具体要求以岗位原文为准。</p>
        {inference.seed_assessment && <details className="research-details"><summary>平台基础参数的留出验证</summary>
          <p>{inference.seed_assessment.year} 年留出 {inference.seed_assessment.n.toLocaleString()} 条多技能招聘信息。
            隐藏一项技能后，前三命中率 {percent(inference.seed_assessment.hits_at_3)}，单项共现基线 {percent(inference.seed_assessment.pair_hits_at_3)}。</p>
        </details>}
        {scope && inference.local_adaptation && inference.local_adaptation.status !== "different_scope" &&
          <details className="research-details"><summary>导入数据对模型的影响</summary>
            <p>{inference.local_adaptation.status === "active" ? "本账号新参数已通过验证。" :
              inference.local_adaptation.status === "baseline" ? "本账号新参数未达到启用门槛，当前采用平台参数。" :
              "当前资料不足以对适配参数做独立验证，采用平台参数。"}</p>
            {inference.local_adaptation.base_hits_at_3 !== undefined && <p>{inference.local_adaptation.holdout_year} 年留出
              {inference.local_adaptation.n?.toLocaleString()} 条多技能招聘信息，前三命中率从 {percent(inference.local_adaptation.base_hits_at_3)}
              变为 {percent(inference.local_adaptation.adapted_hits_at_3!)}。</p>}
          </details>}
        {inference.rank_policy === "guarded" && <p className="research-note">当前采用保守排序，保留关联模型支持的前三候选。</p>}
        {inference.suggestions.length ? <ol>{inference.suggestions.map(s => {
          const row = priority.find(r => r.id === s.id);
          return <li key={s.id}><strong>{labels.get(s.id)}</strong> · 训练支持 {s.support.toLocaleString()} 条
            <ul>{s.anchors.map(a => <li key={a.id}>移除{labels.get(a.id)}后重算，该技能在同一候选集中的排序为第 {a.rank_without} 位</li>)}</ul>
            {row && <p>{row.action}。{row.title_example && <button type="button" onClick={() => open?.(row.title_example!.source_id, row.title_example!.page)}>{row.title_example.name} · 第 {row.title_example.page} 页</button>}</p>}
          </li>;
        })}</ol> : <p>当前有效词表没有更多可补全技能。</p>}
        {(inference.review_unavailable || inference.feedback_learning?.status === "unavailable") && <p role="status">标注服务暂时不可用，可稍后重新分析并标注。</p>}
        {inference.feedback_learning && inference.feedback_learning.status !== "unavailable" && <details className="research-details"><summary>人工反馈对排序有帮助吗？</summary>
          <p>{inference.feedback_learning.status === "active" ? (inference.feedback_learning.published
            ? "本次采用已发布的共同学习参数。" : "本次已采用通过验证的反馈排序。") :
            inference.feedback_learning.status === "collecting" ? "正在积累标注，当前沿用基础排序。" : "反馈排序在留出岗位上的改善未达启用条件，当前沿用基础排序。"}</p>
          <p>其他岗位中，用于训练 {inference.feedback_learning.train_n} 份，独立留出 {inference.feedback_learning.validation_n} 份。
            首次比较至少需要训练 {inference.feedback_learning.minimum_train} 份、验证 {inference.feedback_learning.minimum_validation} 份。</p>
          {inference.feedback_learning.candidate_accuracy !== undefined && <p>在留出岗位上，把标注者认可的技能排在另一项前面的比例：
            基础排序 {percent(inference.feedback_learning.baseline_accuracy!)}，反馈排序 {percent(inference.feedback_learning.candidate_accuracy)}。</p>}
        </details>}
        {inference.review && inference.review_candidates && <SkillFeedbackForm key={inference.review.basis}
          review={inference.review} candidates={inference.review_candidates} labels={labels}
          input={{description, digest, scope, market_profile: profile}} />}
        {!!inference.folds?.length && <details className="research-details"><summary>基础模型的逐年留出验证</summary>
          <p>每次遮住原文词表中的一项技能。每个留出年只使用更早的招聘记录拟合。</p>
          <ul>{inference.folds.map(f => {
            const m = f.results[inference.mode ?? "pooled"];
            return m && <li key={f.year}>{f.year} 年 · {m.n.toLocaleString()} 条 · 前三命中率 {percent(m.methods.released.hits_at_3)}，单项基线 {percent(m.methods.pair.hits_at_3)} · 平均倒数排名 {m.methods.released.mrr.toFixed(3)}</li>;
          })}</ul>
          <small>训练数据指纹 {inference.training_id?.slice(0, 12)}</small>
        </details>}
        {onPlan && !!inference.anchors?.length && <button type="button" onClick={() => onPlan(inference.anchors?.slice(0,12).map(id => ({ id, label: labels.get(id) ?? id })))}>把原文技能带入培养方案设计</button>}
      </div>}
    </details>;
}
