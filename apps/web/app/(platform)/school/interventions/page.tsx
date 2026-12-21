import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { WorkspaceEmpty } from "@/components/organization/workspace-feedback";
export default function Page() {
  return (
    <>
      <OrganizationPageHeader
        title="学生辅导"
        description="根据学生授权材料开展交流与辅导。"
      />
      <WorkspaceEmpty
        unavailable
        title="学生辅导任务未开放"
        description="学生名册与辅导任务关系尚未接入。授权训练摘要可作为单次交流的参考。"
        href="/school/training-reports"
        action="查看授权训练摘要"
      />
    </>
  );
}
