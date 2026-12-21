import { getSchoolCurriculumData } from "@/lib/api/client";
import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { SchoolCurriculumWorkbench } from "@/components/school/curriculum-workbench";
import { AdaptationWorkspace } from "@/components/organization/adaptation-workspace";
import { PROCESS_STAGES, type StageId } from "@/lib/adaptation";

export default async function SchoolCurriculumPage({
  searchParams,
}: {
  searchParams: Promise<{ stage?: string; tab?: string }>;
}) {
  const { stage, tab } = await searchParams;
  const selectedStage = PROCESS_STAGES.some((item) => item.id === stage)
    ? (stage as StageId)
    : "demand";
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  const data = await getSchoolCurriculumData(token);

  return (
    <div className="space-y-4">
      <OrganizationPageHeader
        title="专业与课程"
        description="从产业需求变化出发，核查培养方案与政策原文，形成可复核的调整建议。"
        scene="courses"
      />
      <AdaptationWorkspace role="school" initialStage={selectedStage} initialTab={tab === "research" || (!tab && !stage) ? "research" : "scope"}>
        <SchoolCurriculumWorkbench initialData={data} />
      </AdaptationWorkspace>
    </div>
  );
}
