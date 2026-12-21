import { TrainingFollowup } from "@/components/student/training-followup";
import { getLatestStudentResult } from "@/lib/student-results";
import Link from "next/link";
import { ArrowUpRight, CheckCircle2 } from "lucide-react";
import { getStudentDashboard } from "@/lib/api/client";
import { requireStudentSession } from "@/lib/auth-server";
import { ResumeInsightPanel } from "@/components/student/resume-insight-panel";
import { StudentPageHeader } from "@/components/student/student-page-header";
import { StudentIllustration } from "@/components/student/student-illustration";
import { StudentAbilitySummary } from "@/components/student/student-ability-summary";
import { InterviewSkillFollowup } from "@/components/student/interview-skill-followup";
import { Suspense } from "react";

async function RecentStoryFeedback({ result }: { result: ReturnType<typeof getLatestStudentResult> }) {
  const latest = await result;
  if (!latest) return null;
  return (
    <details className="student-section student-practice-options">
      <summary>查看最近一次剧情练习反馈</summary>
      <StudentAbilitySummary abilities={latest.abilityScores} />
    </details>
  );
}

export default async function StudentDashboardPage() {
  const { studentId, token, user } = await requireStudentSession();
  const result = getLatestStudentResult(studentId, token).catch(() => null);
  const dashboard = await getStudentDashboard(studentId, token);
  return (
    <div>
      <StudentPageHeader
        title={`你好，${user.display_name || "同学"}`}
        description="把目标拆成一次练习、一次复盘和一次尝试。今天，从你最想突破的地方开始。"
        image="learning"
      >
        <Link className="student-primary" href="/student/simulators/growth">
          开始今天的练习 <ArrowUpRight size={16} />
        </Link>
        <Link className="student-text-link" href="/student/profile">
          查看成长档案
        </Link>
        <Link className="student-text-link" href="/student/career-card">我的求职名片</Link>
      </StudentPageHeader>
      <TrainingFollowup />
      <dl className="student-metrics">
        {dashboard.metrics.map((metric) => (
          <div className="student-metric" key={metric.title}>
            <dt>{metric.title}</dt>
            <dd>{metric.value}</dd>
            <small>{metric.hint}</small>
          </div>
        ))}
      </dl>
      <div className="student-dashboard-grid">
        <div>
          <section>
            <div className="student-section-head">
              <div>
                <h2>在情境里，练出自己的答案</h2>
                <p>可以先向角色提问，再选择行动或自由作答。</p>
              </div>
            </div>
            <div className="student-practice-grid">
              {(
                [
                  {
                    type: "growth",
                    title: "成长练习",
                    description:
                      "面向日常生活、学业规划和团队协作，可带入自己的材料练习。",
                  },
                  {
                    type: "career",
                    title: "面试练习",
                    description:
                      "面向职业规划与求职面试，练习怎样把经历讲成能经得起追问的回答。",
                  },
                ] as const
              ).map((item) => (
                <Link
                  className="student-practice"
                  href={`/student/simulators/${item.type === "career" ? "job" : "growth"}`}
                  key={item.type}
                >
                  <div className="student-practice-art">
                    <StudentIllustration kind={item.type} />
                  </div>
                  <div className="student-practice-copy">
                    <h3>{item.title}</h3>
                    <p>{item.description}</p>
                    <span className="student-text-link">
                      进入练习 <ArrowUpRight size={15} />
                    </span>
                  </div>
                </Link>
              ))}
            </div>
          </section>
          <InterviewSkillFollowup />
          <Suspense fallback={<p className="student-loading" role="status">正在读取最近的练习反馈…</p>}>
            <RecentStoryFeedback result={result} />
          </Suspense>
          <div id="resume"><ResumeInsightPanel snapshot={dashboard.resumeSnapshot} /></div>
        </div>
        <aside>
          <section className="student-section">
            <div className="student-section-head">
              <h2>下一步可以做</h2>
            </div>
            {dashboard.todaySuggestions.length ? (
              dashboard.todaySuggestions.map((item, i) => (
                <div className="student-action-row" key={i}>
                  <CheckCircle2 size={17} />
                  <span>{item}</span>
                </div>
              ))
            ) : (
              <p className="text-sm">
                先完成一次练习，找到值得关注的提升方向。
              </p>
            )}
            <Link className="student-text-link mt-5" href="/student/assistant">
              和求职助手聊聊 →
            </Link>
          </section>
          <section className="student-section">
            <StudentIllustration kind="recommendations" />
            <div className="student-section-head">
              <div>
                <h2>看看适合你的机会</h2>
                <p>了解岗位要求与匹配依据，再决定下一步。</p>
              </div>
            </div>
            <Link className="student-secondary" href="/student/recommendations">
              发现岗位 <ArrowUpRight size={15} />
            </Link>
          </section>
        </aside>
      </div>
    </div>
  );
}
