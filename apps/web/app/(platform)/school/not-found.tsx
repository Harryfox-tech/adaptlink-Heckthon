import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { WorkspaceEmpty } from "@/components/organization/workspace-feedback";
export default function SchoolNotFound() {
  return <div className="space-y-6"><OrganizationPageHeader title="这份学生画像不可访问" description="学生画像须在当前账号授权的名册范围内读取。" /><WorkspaceEmpty scene="people" title="请从可访问的学生记录继续" description="返回画像列表核对范围，也可查看学生明确授权的训练摘要。" href="/school/students" action="返回学生画像" /></div>;
}
