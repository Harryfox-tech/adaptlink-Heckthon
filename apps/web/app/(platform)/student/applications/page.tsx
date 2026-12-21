import Link from "next/link";
import { getOpenJobForApplication, getStudentApplications, getStudentResumeDraft } from "@/lib/api/client";
import { requireStudentSession } from "@/lib/auth-server";
import { ApplicationStudio } from "@/components/student/application-studio";

import { StudentPageHeader } from "@/components/student/student-page-header";

export default async function StudentApplicationsPage({
  searchParams,
}: {
  searchParams?: Promise<{
    jobId?: string;
    from?: string;
    resume?: string;
  }>;
}) {
  const { studentId, token } = await requireStudentSession();
  const resolved = (await searchParams) ?? {};
  const fromDesktop = resolved.from === "desktop";
  const [applications, openJob] = await Promise.all([
    getStudentApplications(studentId, token),
    resolved.jobId && token ? getOpenJobForApplication(studentId, resolved.jobId, token).catch(() => null) : null,
  ]);
  const selectedJob = openJob ? {
    jobId: openJob.job_id, jobTitle: openJob.title, company: openJob.company, companyId: openJob.company_id,
  } : undefined;
  const wantsResume = fromDesktop && resolved.resume === "latest" && !!selectedJob;
  const saved = wantsResume
    ? await getStudentResumeDraft(studentId, token).catch(() => undefined)
    : null;

  return (
    <>
      <div className="space-y-4">
        <StudentPageHeader
          title="简历与投递工作台"
          description="按步骤准备岗位信息、简历解析和定制测评，确认材料完整后再同步给企业。"
          image="applications"
        />
        {resolved.jobId && !openJob && <p role="status">暂时无法核验此岗位。可从岗位推荐重新选择在招岗位。</p>}
        {saved && selectedJob && (
          <section className="student-section">
            <div className="student-section-head">
              <div>
                <h2>来自我的材料夹</h2>
                <p>已带入简历「{saved.analysis.resumeName}」。投递前可以核对原文和附加报告。</p>
                {saved.analysis.targetJob !== selectedJob.jobTitle && <p role="status">原解析的目标不同，请按本次岗位重新解析。</p>}
              </div>
              <Link className="student-text-link" href={saved.analysis.targetJob === selectedJob.jobTitle ? "#application-step-5" : "#application-step-2"}>
                {saved.analysis.targetJob === selectedJob.jobTitle ? "去确认投递" : "检查并解析简历"}
              </Link>
            </div>
          </section>
        )}
        {wantsResume && !saved && <p role="status" className="student-section">{saved === undefined ? "暂时无法读取已保存的简历。可刷新重试，或在下方上传文件。" : "账号还没有保存的简历。请在下方上传文件或粘贴简历内容。"}</p>}
        <ApplicationStudio
          key={JSON.stringify([selectedJob?.jobId, fromDesktop, resolved.resume, saved?.analysis.analysisId])}
          initialItems={applications}
          selectedJob={selectedJob}
          desktopDraft={fromDesktop && !!selectedJob}
          savedResume={saved ?? undefined}
        />
      </div>
    </>
  );
}
