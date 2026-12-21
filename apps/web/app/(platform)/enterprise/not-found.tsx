import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { WorkspaceEmpty } from "@/components/organization/workspace-feedback";
export default function EnterpriseNotFound() {
  return <div className="space-y-6"><OrganizationPageHeader title="这份记录不可访问" description="记录可能已删除，或未授权给当前企业。" /><WorkspaceEmpty scene="inbox" title="请从已授权的投递记录继续" description="返回本企业收件箱，查看仍可访问的候选人材料。" href="/enterprise/applications" action="返回投递收件箱" /></div>;
}
