"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, Bookmark } from "lucide-react";
import glass from "./student-desktop.module.css";
import styles from "./job-target.module.css";

type Target = {
  title:string; company:string; new_jobs:number; action:string; url:string;
  topic?:string; reason?:string; observations?:number; previous_report?:string | null;
};

export function JobTarget({owner}:{owner:string}) {
  const [target, setTarget] = useState<Target | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/recommendations/target?student_id="+encodeURIComponent(owner), {
      cache:"no-store", signal:controller.signal,
    }).then(async res => {
      if (!res.ok) return;
      const result: Target | null = await res.json();
      if (!controller.signal.aborted) setTarget(result);
    }).catch(() => { /* The job app remains available if the optional widget is offline. */ });
    return () => controller.abort();
  }, [owner]);
  if (!target) return null;
  return <section className={`${glass.widget} ${glass.progressWidget} ${styles.target}`} aria-label="目标岗位">
    <div className={glass.progressHeading}>
      <Link href="/student/recommendations" prefetch={false}><Bookmark size={14}/>目标岗位</Link>
      {target.observations !== undefined && <span>{target.observations} 条独立观察</span>}
    </div>
    <strong>{target.title} · {target.company}</strong>
    {target.topic && <span>{target.topic} · {target.reason}</span>}
    <div className={glass.progressHeading}>
      <Link href={target.url} prefetch={false} className={styles.action}>{target.action}<ArrowRight size={14}/></Link>
      {target.previous_report && <Link href={target.previous_report} prefetch={false}>回看报告</Link>}
    </div>
    {target.new_jobs > 0 && <Link href="/student/recommendations?view=fresh" prefetch={false} className={styles.fresh}>
      近 7 天 · 关注后新增 {target.new_jobs} 个同技能岗位 <ArrowRight size={14}/>
    </Link>}
  </section>;
}
