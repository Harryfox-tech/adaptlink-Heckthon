"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { interviewFocusHref, readPracticeFocus, type PracticeFocus } from "@/lib/practice-setup";

export function InterviewSkillFollowup() {
  const [focus, setFocus] = useState<PracticeFocus | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    void readPracticeFocus(controller.signal).then(setFocus).catch(() => {
      if (!controller.signal.aborted) setFailed(true);
    });
    return () => controller.abort();
  }, []);

  return <section className="student-section">
    <div className="student-section-head">
      <div><h2>面试练习 · 补充技能</h2>
        <p>围绕目标岗位，练习面试官会追问的能力，为简历里的技能准备具体证据。</p>
      </div>
      <Link className="student-text-link" href="/student/simulators/job">打开面试练习 <ArrowUpRight size={15} /></Link>
    </div>
    {!focus && <p role="status" className="text-sm">{failed ? "技能线索暂时无法读取，可以直接选一道面试例题。" : "正在读取你的训练与简历线索…"}</p>}
    {focus && (focus.items.length ? <ul className="student-practice-evidence">
      {focus.items.map(item => <li key={item.kind + item.skill}>
        <strong>{item.skill}</strong>
        <p>{item.reason}</p>
        <div className="flex flex-wrap gap-3 mt-2">
          <Link className="student-text-link" href={interviewFocusHref(item.skill, focus.target_job, item.kind)}>练习这项技能 <ArrowUpRight size={14} /></Link>
          <Link className="student-text-link" href={item.source}>查看依据</Link>
        </div>
      </li>)}
    </ul> : <p className="text-sm">先用一个真实经历练习「讲清个人贡献」。提交简历分析或完成独立训练后，这里会根据你的记录给出练习方向。</p>)}
  </section>;
}
