"use client";

import { useState } from "react";
import { researchApi, type ResearchScope } from "@/lib/research";

type Label = { preferred: string; other: string; shared: boolean };
export type SkillReview = { key: string; basis: string; owner_id: string; can_share: boolean; saved: Label | null };

export function SkillFeedbackForm({ review, candidates, labels, input }: {
  review: SkillReview; candidates: string[]; labels: Map<string, string>;
  input: { description: string; digest?: string; market_profile: string; scope?: ResearchScope };
}) {
  const [saved, setSaved] = useState(review.saved);
  const [preferred, setPreferred] = useState(review.saved?.preferred ?? "");
  const [other, setOther] = useState(review.saved?.other ?? "");
  const [shared, setShared] = useState(review.saved?.shared ?? false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const choices = [...candidates].sort((a, b) => (labels.get(a) ?? a).localeCompare(labels.get(b) ?? b, "zh-CN"));
  async function submit(action: "save" | "withdraw" | "stop") {
    if (busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      if (action === "save") {
        const value = await researchApi<Label>("/job-skills/feedback", { method: "PUT",
          body: JSON.stringify({ ...input, key: review.key, basis: review.basis, preferred, other, shared }) });
        setSaved(value);
        setNotice("标注已保存。分析其他岗位时，系统会重新检验反馈能否改善排序。");
      } else if (action === "withdraw") {
        const result = await researchApi<{ withdrawn: boolean }>("/job-skills/feedback/" + review.key, { method: "DELETE" });
        setSaved(null); setPreferred(""); setOther(""); setShared(false);
        setNotice(result.withdrawn ? "本条标注已撤回。" : "当前账号没有这条标注，请重新识别岗位。");
      } else {
        const result = await researchApi<{ changed: number }>("/job-skills/stop-sharing", {
          method: "POST", body: JSON.stringify({ owner_id: review.owner_id }) });
        setShared(false); setSaved(old => old ? { ...old, shared: false } : null);
        setNotice(`本账号 ${result.changed} 条标注已停止共享，仍可用于本账号学习。`);
      }
    } catch (err) { setError(err instanceof Error ? err.message : "未能保存，请重试。"); }
    finally { setBusy(false); }
  }
  return <details className="research-details"><summary>{saved ? "查看或修改我的岗位标注" : "我了解这个岗位，校正技能顺序"}</summary>
    <p>根据你对这份岗位的了解，选出更符合实际要求的一项，再选一项相对次要的技能。拿不准的岗位可以跳过。</p>
    <fieldset disabled={busy} className="research-skill-input research-skill-feedback">
      <legend>两项技能对照</legend>
      <label>更符合岗位要求<select aria-label="更符合岗位要求" value={preferred} onChange={e => setPreferred(e.target.value)}>
        <option value="">请选择</option>{choices.map(id => <option key={id} value={id} disabled={other === id}>{labels.get(id) ?? id}</option>)}</select></label>
      <label>相对次要<select aria-label="相对次要" value={other} onChange={e => setOther(e.target.value)}>
        <option value="">请选择</option>{choices.map(id => <option key={id} value={id} disabled={preferred === id}>{labels.get(id) ?? id}</option>)}</select></label>
      {review.can_share && <label><input type="checkbox" checked={shared} onChange={e => setShared(e.target.checked)} /> 允许本条结构化技能标注参与跨账号共同学习</label>}
      <p className="research-note">默认仅本账号使用。授权共享后，技能标注可参与平台的定期训练。你可以随时撤回授权。</p>
      <div><button type="button" className="research-primary" disabled={!choices.includes(preferred) || !choices.includes(other) || preferred === other}
        onClick={() => void submit("save")}>{busy ? "处理中…" : "保存标注"}</button>
        {saved && <button type="button" onClick={() => void submit("withdraw")}>撤回本条标注</button>}</div>
      <button type="button" onClick={() => void submit("stop")}>停止共享本账号的全部标注</button>
    </fieldset>
    {notice && <p role="status">{notice}</p>}{error && <p role="alert">{error}</p>}
  </details>;
}
