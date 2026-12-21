"use client";

import Link from "next/link";
import { useMemo, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { Bookmark, CircleMinus } from "lucide-react";
import { difficultyName } from "@/lib/growth";
import styles from "./opportunity.module.css";
import { JobMatch } from "@/lib/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { BriefcaseBusiness, CheckCircle2, MoveRight } from "lucide-react";

export function JobRecommendationList({
  jobs,
  showApplyAction = false,
  availability, owner, personal, mode, skillKernel, freshOnly,
}: {
  owner?: string;
  freshOnly?: boolean;
  personal?: boolean;
  mode?: string;
  skillKernel?: boolean;
  jobs: (Omit<JobMatch, "matchScore"> & { matchScore: number | null;
    preference?: "follow" | "less" | null; effect?: "up" | "down" | null;
    newSkill?: string | null;
    baseline?: number; exploration?: boolean;
    evidence?: {label:string;count:number;url:string;difficulty:string} | null;
  })[];
  showApplyAction?: boolean;
  availability?: "available" | "empty" | "unavailable";
}) {
  const router = useRouter();
  const [saving, setSaving] = useState(false);
  const [refreshing, refresh] = useTransition();
  const [message, announce] = useState("");
  const [filter, choose] = useState(freshOnly && personal ? "fresh" : "all");
  const freshCount = jobs.filter(job=>job.newSkill).length;
  async function mark(jobId:string, value:"follow"|"less"|"clear") {
    if (!owner || saving || refreshing) return;
    setSaving(true);
    announce("");
    try {
      const response = await fetch("/api/v1/recommendations/preference", {
        method:"PUT", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({student_id:owner,job_id:jobId,value}),
      });
      if(!response.ok) {
        const problem = await response.json().catch(()=>null);
        throw Error(typeof problem?.detail === "string" ? problem.detail : "保存失败，请重试。");
      }
      announce(value==="follow" ? "已关注，回到桌面即可继续准备。" : value==="less" ? "已调整排序，可在「减少推荐」中恢复。" : "已撤销标记，重新计算推荐。");
      refresh(()=>router.refresh());
    } catch(e) {announce(e instanceof Error? e.message:"未能保存，请重试。");}
    finally {setSaving(false);}
  }
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("recommended");
  const visibleJobs = useMemo(() => {
    const list = jobs.filter(job => (filter === "all" || job.preference === filter || (filter==="fresh" && job.newSkill)) && `${job.title} ${job.company} ${job.reasons.join(" ")}`.toLowerCase().includes(query.trim().toLowerCase()));
    return sort === "score" ? [...list].sort((a, b) => (b.matchScore ?? -1) - (a.matchScore ?? -1) || (a.baseline ?? 0) - (b.baseline ?? 0)) : list;
  }, [jobs, query, sort, filter]);
  return (
    <Card>
      <CardHeader>
        <CardTitle>{showApplyAction ? "平台在招岗位" : "剧情练习中的岗位参考"}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {personal && jobs.length > 0 && <>
          <div className={styles.controls}>
            {([["all","全部岗位"],["follow","我关注的"],["less","减少推荐"]] as const).map(([id,label])=>
              <button type="button" key={id} aria-pressed={filter===id} onClick={()=>choose(id)}>{label} <span>{id==="all"?jobs.length:jobs.filter(j=>j.preference===id).length}</span></button>)}
            {(freshCount>0 || filter==="fresh") && <button type="button" aria-pressed={filter==="fresh"} onClick={()=>choose("fresh")}>同技能上新 <span>{freshCount}</span></button>}
          </div>
          {filter==="fresh" && <p className={styles.explain}>最近 50 个在招岗位中，近 7 天在你关注目标后发布、明确要求相同技能且尚未标记的岗位。</p>}
          <details className={styles.explain}>
            <summary>推荐顺序怎么来的？</summary>
            <p>关注会置顶岗位，最近关注的在招岗位会出现在桌面。减少推荐会把岗位移到后面。两种选择只用于你的个人排序，取消后移除对应信号。</p>
            <p>{mode==="guarded"?"历史偏好难以预测，已暂停对相似岗位的调整。":mode==="cold"?"还没有标记，先参考简历覆盖和独立练习记录。":skillKernel?"根据岗位用词、技能关联和你的选择重新排序，偶尔保留不同方向。":"根据岗位用词和你的选择重新排序，偶尔保留不同方向。"}</p>
            <p>同一量规和难度下有至少三次不同任务的独立记录，才会参考岗位明确列出的同名能力。简历覆盖率只统计明确提及的技能，无法预测录用概率。</p>
          </details>
          {message && <p role="status" className={styles.notice}>{message}</p>}
        </>}
        {showApplyAction && jobs.length > 0 && <div className="student-job-toolbar"><label>搜索岗位或企业<input type="search" value={query} onChange={e => setQuery(e.target.value)} placeholder="输入岗位、公司或技能" /></label><label>排列方式<select value={sort} onChange={e => setSort(e.target.value)}><option value="recommended">{personal ? "为我推荐" : "默认顺序"}</option><option value="score">简历技能覆盖从高到低</option></select></label><p role="status">{visibleJobs.length} 个机会</p></div>}
        {jobs.length === 0 ? (
          <EmptyState
            icon={<BriefcaseBusiness className="h-5 w-5" />}
            title={availability === "unavailable" ? "岗位暂时无法读取" : showApplyAction ? "岗位推荐暂未开放" : "暂无剧情岗位参考"}
            description={availability === "unavailable" ? "请稍后刷新页面查看。" : showApplyAction ? "企业发布真实在招岗位后，这里会更新。" : "完成练习后，可查看本次剧情反馈。"}
            action={
              <Button asChild size="sm">
                <Link href="/student/simulators/job">开始求职模拟</Link>
              </Button>
            }
          />
        ) : null}
        {jobs.length > 0 && visibleJobs.length === 0 && <div className="student-empty"><h3>没有找到对应岗位</h3><p>试试更短的关键词，或清空搜索查看所有推荐。</p><button type="button" className="student-secondary" onClick={() => {setQuery("");choose("all");}}>查看全部</button></div>}
        {visibleJobs.map((job) => (
          <article key={job.jobId} className="rounded-[18px] border border-white/10 bg-white/[0.04] p-4 md:p-5">
            <div className="mb-3 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <h3 className="font-display text-lg font-semibold text-white">{job.title}</h3>
                <p className="mt-1 text-sm text-white/60">{job.company}</p>
              </div>
              {job.matchScore !== null && <p className="shrink-0 text-sm font-semibold text-emerald-200">{showApplyAction ? "简历技能覆盖" : "剧情匹配度"} {job.matchScore}%</p>}
            </div>
            {job.matchScore !== null && <Progress value={job.matchScore} aria-label={`${job.title} ${showApplyAction ? "简历技能覆盖" : "剧情匹配度"} ${job.matchScore}%`} />}
            <ul className="mt-4 grid gap-2 text-sm text-white/70 md:grid-cols-2">
              {job.reasons.map((reason) => (
                <li key={reason} className="flex gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-cyan-300" aria-hidden />
                  <span>{reason}</span>
                </li>
              ))}
            </ul>
            {personal && <div className={styles.signals}>
              {job.newSkill && <span>新岗位 · 同样要求 {job.newSkill}</span>}
              {sort==="recommended" && job.effect && <span>{job.effect==="up"?"个人偏好上调":"个人偏好下调"}</span>}
              {sort==="recommended" && job.exploration && <span>探索其他方向</span>}
              {job.evidence && <Link href={job.evidence.url}>查看{job.evidence.label}证据 · {difficultyName(job.evidence.difficulty)} · {job.evidence.count} 次独立练习</Link>}
            </div>}
            {showApplyAction ? (
              <div className="mt-5 flex flex-wrap justify-end gap-3 border-t border-white/10 pt-4">
                {personal && <div className={styles.mark}>
                  <button type="button" disabled={saving||refreshing} aria-pressed={job.preference==="follow"} onClick={()=>mark(job.jobId,job.preference==="follow"?"clear":"follow")}><Bookmark size={15}/>{job.preference==="follow"?"取消关注":"关注岗位"}</button>
                  <button type="button" disabled={saving||refreshing} aria-pressed={job.preference==="less"} onClick={()=>mark(job.jobId,job.preference==="less"?"clear":"less")}><CircleMinus size={15}/>{job.preference==="less"?"恢复推荐":"减少类似"}</button>
                </div>}
                {personal && job.preference==="follow" && <Link className="student-text-link" prefetch={false} href={`/student/simulators/lab?practiceJob=${encodeURIComponent(job.jobId)}`}>专项练习</Link>}
                <Link className="student-text-link"
                  href={`/student/simulators/job?${new URLSearchParams({ target: job.title, jobId: job.jobId })}`}>练习这个岗位</Link>
                <Button asChild size="sm">
                  <Link
                    href={`/student/applications?jobId=${encodeURIComponent(job.jobId)}&jobTitle=${encodeURIComponent(job.title)}&company=${encodeURIComponent(job.company)}`}
                  >
                    准备投递 <MoveRight className="h-4 w-4" aria-hidden />
                  </Link>
                </Button>
              </div>
            ) : null}
          </article>
        ))}
      </CardContent>
    </Card>
  );
}
