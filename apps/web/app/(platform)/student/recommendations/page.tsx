import { getJobRecommendations } from "@/lib/api/client";
import { requireStudentSession } from "@/lib/auth-server";
import { JobRecommendationList } from "@/components/simulator/job-recommendation-list";
import { StudentPageHeader } from "@/components/student/student-page-header";

export default async function StudentRecommendationsPage({searchParams}:{searchParams:Promise<{view?:string}>}) {
  const fresh = (await searchParams).view === "fresh";
  const { studentId, token } = await requireStudentSession();
  const recommendations = await getJobRecommendations(studentId, token);

  return (
    <div className="space-y-4">
      <StudentPageHeader
        title="岗位推荐中心"
        description="关注想去的岗位，回到桌面就能继续练习。你可以随时撤销标记。"
        image="recommendations"
      />
      <JobRecommendationList key={studentId+String(fresh)} freshOnly={fresh} owner={studentId} personal={recommendations.preferencesAvailable} mode={recommendations.mode} skillKernel={recommendations.skillKernel} jobs={recommendations.items} availability={recommendations.status} showApplyAction />
    </div>
  );
}
