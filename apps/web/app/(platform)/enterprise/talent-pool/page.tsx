import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { WorkspaceEmpty } from "@/components/organization/workspace-feedback";
export default function Page() {
  return (
    <>
      <OrganizationPageHeader
        title="人才池"
        description="管理学生明确授权建立的持续联系。"
      />
      <WorkspaceEmpty
        unavailable
        title="人才池未开放"
        description="人才池授权流程尚未开放。可先处理主动投递到本企业职位的候选人。"
        href="/enterprise/applications"
        action="查看投递收件箱"
      />
    </>
  );
}
