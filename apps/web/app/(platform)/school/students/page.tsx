import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { WorkspaceEmpty } from "@/components/organization/workspace-feedback";
export default function Page() {
  return (
    <>
      <OrganizationPageHeader
        title="学生画像"
        description="查看名册范围内的学生能力与成长记录。"
      />
      <WorkspaceEmpty
        unavailable
        title="学生画像未开放"
        description="当前高校账号尚未绑定学校名册。可先查看学生主动分享给当前账号的训练摘要。"
        href="/school/training-reports"
        action="查看授权训练摘要"
      />
    </>
  );
}
