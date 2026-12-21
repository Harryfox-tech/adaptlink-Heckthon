import Link from "next/link";
import { BookOpen, BriefcaseBusiness, ChevronRight, CircleCheck, Inbox, Plus, UserRound, Users } from "lucide-react";
import { getAuthToken } from "@/lib/auth-server";
import {
  getOpenPositions, getPendingApplications, getSchoolPreparation, getSchoolProjectsData,
} from "@/lib/api/client";
import { DATASET_LABELS, PROCESS_STAGES } from "@/lib/adaptation";
import type { OrganizationRole } from "./organization-apps";
import glass from "@/components/student/student-desktop.module.css";
import styles from "./desktop-metrics.module.css";

const tile = `${glass.widget} ${styles.tile}`;
const panel = `${glass.widget} ${styles.panel}`;
const curriculum = "/school/curriculum";
const projects = "/school/projects";
const jobs = "/enterprise/jobs";
const inbox = "/enterprise/applications";

export function LoadingMetrics() {
  return <section className={panel} role="status">正在读取工作数据…</section>;
}

function Publish({ href, title }: { href: string; title: string }) {
  return (
    <Link className={styles.publish} href={href + "?publish=1"} prefetch={false}>
      <Plus size={14} aria-hidden="true" />{title}
    </Link>
  );
}

async function SchoolWidgets({ token }: { token: string | null }) {
  const [workspace, practice] = await Promise.all([
    getSchoolPreparation(token).catch(() => null),
    getSchoolProjectsData(token).catch(() => null),
  ]);
  const plan = workspace?.storage_status === "unavailable" ? null : workspace;
  const kinds = Object.keys(DATASET_LABELS);
  const ready = plan?.checks.filter(c => kinds.includes(c.key) && c.status === "ready").length;
  const scoped = plan?.checks.some(c => c.key === "scope" && c.status === "ready");
  const open = practice?.projects.filter(p => p.status === "招募中");
  const seats = open?.reduce((n, p) => n + p.slots, 0);
  return (
    <>
      <Link className={tile} data-tone="blue" href={curriculum + (scoped ? "?tab=data" : "?tab=scope")} prefetch={false}>
        <h2><BookOpen size={17} />专业资料</h2>
        <div className={styles.stat}>
          {ready ?? "—"}<small> / {kinds.length} 类</small>
          <svg className={styles.ring} viewBox="0 0 40 40" aria-hidden="true">
            <circle cx="20" cy="20" r="17" />
            <circle cx="20" cy="20" r="17" pathLength={kinds.length} strokeDasharray={`${ready ?? 0} ${kinds.length}`} />
          </svg>
        </div>
        <span className={styles.note}>{!plan ? "资料读取失败" : plan.scope.major || "尚未设置专业"}</span>
        <span className={styles.publish}>{scoped ? "管理资料" : "设置专业"}<ChevronRight size={14} /></span>
      </Link>
      <section className={tile} data-tone="mint">
        <Link href={projects} prefetch={false}>
          <h2><Users size={17} />实践招募</h2>
          <div className={styles.stat}>{open?.length ?? "—"}<small> 个项目</small></div>
          <span className={styles.note}>{practice ? `共 ${seats} 个招募名额` : "项目读取失败"}</span>
        </Link>
        <Publish href={projects} title="发布项目" />
      </section>
      <section className={panel} aria-label="专业调整">
        <header>
          <h2>专业调整</h2>
          <Link href={curriculum + "?tab=scope"} prefetch={false}>{scoped ? "分析范围" : "设置范围"}<ChevronRight size={14} /></Link>
        </header>
        {!plan ? <p role="status">暂时无法读取专业资料，请到专业与课程查看。</p> :
          PROCESS_STAGES.filter(stage => stage.id !== "action").map(({ id, title }, index) => {
            const stage = plan.stages.find(s => s.id === id);
            const available = stage?.status === "inputs_ready";
            const tab = !scoped ? "scope" : available ? "analysis" : "data";
            const missing = stage?.missing_labels ?? [];
            return (
              <Link key={id} className={styles.row} href={`${curriculum}?stage=${id}&tab=${tab}`} prefetch={false}>
                <span className={styles.index} data-ready={available}>
                  {available ? <CircleCheck size={15} /> : index + 1}
                </span>
                <strong>{title}</strong>
                <span className={styles.detail} title={missing.join("、")}>
                  {!scoped ? ["填写专业与地区", "核对课程与岗位", "规划课程与学时", "对照就业数据"][index]
                    : available ? "资料已备齐" : missing.length ? `待补${missing[0]}${missing.length > 1 ? "等" + missing.length + "类" : ""}` : "查看资料"}
                </span>
                <ChevronRight size={14} />
              </Link>
            );
          })}
      </section>
    </>
  );
}

async function EnterpriseWidgets({ token }: { token: string | null }) {
  const [positions, pending] = await Promise.all([
    getOpenPositions(token).catch(() => null),
    getPendingApplications(token).catch(() => null),
  ]);
  const count = (status: string) => pending ? pending.status_counts[status] ?? 0 : "—";
  const total = pending && Object.values(pending.status_counts).reduce((a, b) => a + b, 0);
  const filter = (status: string) => `${inbox}?status=${status}`;
  return (
    <>
      <section className={tile} data-tone="blue">
        <Link href={jobs} prefetch={false}>
          <h2><BriefcaseBusiness size={17} />在招职位</h2>
          <div className={styles.stat}>{positions?.length ?? "—"}<small> 个</small></div>
          <span className={styles.note}>{!positions ? "职位读取失败" : positions[0]?.title || "暂无在招职位"}</span>
        </Link>
        <Publish href={jobs} title="发布职位" />
      </section>
      <section className={tile} data-tone="amber">
        <Link href={inbox} prefetch={false}>
          <h2><Inbox size={17} />累计投递</h2>
          <div className={styles.stat}>{total ?? "—"}<small> 份</small></div>
        </Link>
        <div className={styles.split}>
          {["面试中", "已录用"].map(status => (
            <Link key={status} href={filter(status)} prefetch={false}>
              <strong>{count(status)}</strong>{status}
            </Link>
          ))}
        </div>
      </section>
      <section className={panel} aria-label="待筛选投递">
        <header>
          <h2>待筛选投递 <span className={styles.badge}>{pending?.total ?? "—"}</span></h2>
          <Link href={filter("已投递")} prefetch={false}>查看全部<ChevronRight size={14} /></Link>
        </header>
        {!pending ? <p role="status">暂时无法读取投递，请到收件箱重试。</p> :
          pending.items.length ? pending.items.map(item => (
            <Link key={item.application_id} className={styles.row} href={`${inbox}/${encodeURIComponent(item.application_id)}`} prefetch={false}>
              <span className={styles.avatar} aria-hidden="true">{item.student_name ? Array.from(item.student_name)[0] : <UserRound size={16} />}</span>
              <span className={styles.candidate}>
                <strong>{item.student_name || `候选人 · ${item.student_id.slice(-4)}`}</strong>
                <span>{item.job_title}</span>
              </span>
              <time className={styles.detail}>{item.applied_at.slice(0, 10)}</time>
              <ChevronRight size={14} />
            </Link>
          )) : (
            <div className={styles.empty}>
              <CircleCheck size={26} aria-hidden="true" />
              <strong>暂无待筛选投递</strong>
              <p>{positions?.length === 0 ? "发布职位后，可在这里直接查看投递材料。" : "新投递会按时间倒序显示在这里。"}</p>
            </div>
          )}
      </section>
    </>
  );
}

export async function DesktopMetrics({ role }: { role: OrganizationRole }) {
  const token = await getAuthToken();
  return role === "school" ? <SchoolWidgets token={token} /> : <EnterpriseWidgets token={token} />;
}
