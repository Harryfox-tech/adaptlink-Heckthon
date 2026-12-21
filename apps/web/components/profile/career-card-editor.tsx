"use client";

import { useState, type FormEvent } from "react";
import { Plus, Save } from "lucide-react";
import { EvidencePicker } from "@/components/student/growth-panel";
import { CareerCard } from "./career-card";
import { saveCareerCard } from "@/lib/api/client";
import type { CareerCard as CareerCardData } from "@/lib/types";

export function CareerCardEditor({ name, initial }: { name: string; initial: CareerCardData }) {
  const [card, setCard] = useState(initial);
  const [skillText, setSkillText] = useState(initial.skills.join("、"));
  const [pending, setPending] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const skills = Array.from(new Set(skillText.split(/[,，、\n]/).map(skill => skill.trim()).filter(Boolean)));
  const setField = <K extends keyof CareerCardData>(key: K, value: CareerCardData[K]) => {
    setCard(previous => ({ ...previous, [key]: value }));
    setStatus("");
  };

  async function save(event: FormEvent) {
    event.preventDefault();
    if (pending) return;
    setError("");
    setStatus("");
    if (skills.length > 12 || skills.some(skill => skill.length > 32)) {
      setError("最多填写 12 项技能，每项最多 32 字。");
      return;
    }
    setPending(true);
    try {
      const saved = await saveCareerCard({ ...card, skills });
      setCard(saved);
      setSkillText(saved.skills.join("、"));
      setStatus(saved.share_with_application_companies ? "已保存。收到你投递的企业可以查看这张名片。" : "已保存为私密名片。");
    } catch (e) {
      setError(e instanceof Error ? e.message : "名片保存未完成，请重试。");
    } finally {
      setPending(false);
    }
  }

  return <div className="career-card-editor">
    <form className="student-section" onSubmit={save}>
      <div className="student-section-head"><div><h2>编辑名片</h2><p>写上你想让招聘方了解的经历和作品。</p></div></div>
      <fieldset disabled={pending} className="student-form-grid">
        {([ ["target_role", "求职方向", 100], ["school", "学校", 80], ["major", "专业", 80] ] as const).map(([key, label, length]) =>
          <div key={key} className={key === "target_role" ? "full" : undefined}>
            <label htmlFor={key}>{label}</label><input id={key} maxLength={length} value={card[key]} onChange={e => setField(key, e.target.value)} />
          </div>)}
        <div className="full"><label htmlFor="career-intro">自我介绍</label>
          <textarea id="career-intro" rows={3} maxLength={480} value={card.introduction} onChange={e => setField("introduction", e.target.value)} /></div>
        <div className="full"><label htmlFor="career-skills">技能</label><input id="career-skills" maxLength={400} value={skillText} placeholder="用顿号或逗号分隔" onChange={e => { setSkillText(e.target.value); setStatus(""); }} /></div>
        <div className="full">
          <div className="flex flex-wrap items-center justify-between gap-3"><h3 className="font-semibold">项目与作品</h3>
            <button type="button" className="student-secondary" disabled={card.projects.length >= 3} onClick={() => setField("projects", [...card.projects, { title: "", contribution: "", url: "" }])}>
              <Plus size={16} aria-hidden /> 添加项目
            </button>
          </div>
          {card.projects.map((project, index) => <div className="career-card-project-fields student-form-grid" key={index}>
            {([ ["title", "项目名称", 80], ["contribution", "我的贡献", 480], ["url", "作品链接（选填）", 600] ] as const).map(([key, label, length]) => {
              const id = `career-${key}-${index}`;
              const change = (value: string) => setField("projects", card.projects.map((row, i) => i === index ? { ...row, [key]: value } : row));
              return <div key={key} className="full"><label htmlFor={id}>{label}</label>
                {key === "contribution" ? <textarea id={id} required rows={2} maxLength={length} value={project[key]} onChange={e => change(e.target.value)} /> :
                  <input id={id} type={key === "url" ? "url" : "text"} required={key === "title"} maxLength={length} value={project[key]} onChange={e => change(e.target.value)} />}
              </div>;
            })}
            <button className="student-text-link full" type="button" onClick={() => setField("projects", card.projects.filter((_, i) => i !== index))}>移除这个项目</button>
          </div>)}
        </div>
        <EvidencePicker selected={card.training_evidence ?? []} onChange={items=>setField("training_evidence", items)} />
        <label className="career-card-toggle full"><input type="checkbox" checked={card.share_with_application_companies} onChange={e => setField("share_with_application_companies", e.target.checked)} />
          <span>允许收到我投递的企业查看名片</span>
        </label>
        <div className="full"><button type="submit" className="student-primary"><Save size={16} aria-hidden /> {pending ? "正在保存…" : "保存名片"}</button></div>
      </fieldset>
      {status && <p role="status" className="text-sm">{status}</p>}
      {error && <p role="alert" className="student-error">{error}</p>}
    </form>
    <section className="min-w-0" aria-label="名片预览">
      <h2 className="font-semibold mb-3">名片预览</h2>
      <CareerCard name={name} data={{ ...card, skills: skills.slice(0, 12), projects: card.projects.filter(project => project.title.trim()) }} />
    </section>
  </div>;
}
