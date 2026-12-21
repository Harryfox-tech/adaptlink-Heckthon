import { difficultyName } from "@/lib/growth";
import { ArrowUpRight, GraduationCap } from "lucide-react";
import type { CareerCard as CareerCardData } from "@/lib/types";
import "./career-card.css";

export function CareerCard({ name, data }: { name: string; data: CareerCardData }) {
  const initials = Array.from(name.trim()).slice(0, 2).join("");
  const education = [data.school, data.major].filter(Boolean).join(" · ");
  return <article className="career-card" aria-label="个人名片">
    <header className="career-card-header">
      <div className="career-card-avatar" aria-hidden="true">{initials}</div>
      <div className="career-card-identity">
        <h2>{name}</h2>
        {data.target_role && <p className="career-card-target">{data.target_role}</p>}
        {education && <p className="career-card-education"><GraduationCap size={16} aria-hidden />{education}</p>}
      </div>
    </header>
    {(data.introduction || data.skills.length > 0 || data.projects.length > 0 || !!data.training_evidence?.length) && <div className="career-card-body">
      {data.introduction && <section className="career-card-introduction"><h3>关于我</h3><p>{data.introduction}</p></section>}
      {data.skills.length > 0 && <section><h3>技能</h3><ul className="career-card-skills">
        {data.skills.map(skill => <li key={skill}>{skill}</li>)}
      </ul></section>}
      {!!data.training_evidence?.length && <section>
        <h3>独立训练记录</h3>
        {data.training_evidence.map(item => <p key={item.key}>{item.label} · {difficultyName(item.difficulty)} · 等级 {item.level}/3 · {item.date}</p>)}
        <small>平台记录的单次模拟表现，仅适用于该次任务。</small>
      </section>}
      {data.projects.length > 0 && <section className="career-card-projects"><h3>项目与作品</h3>
        {data.projects.map((project, index) => <article key={`${index}-${project.title}`}>
          <div><h4>{project.title}</h4><p>{project.contribution}</p></div>
          {project.url && /^https?:\/\//i.test(project.url) && <a href={project.url} target="_blank" rel="noopener noreferrer">
            查看作品 <ArrowUpRight size={16} aria-hidden />
          </a>}
        </article>)}
      </section>}
    </div>}
  </article>;
}
