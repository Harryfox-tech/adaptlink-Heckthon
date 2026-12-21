import { ReceivedReports } from "@/components/simulator/report-sharing";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
export default function TrainingReportsPage() {
  return (
    <>
      <OrganizationPageHeader
        title="授权训练摘要"
        description="阅读学生主动分享给当前账号的有效报告。名册尚未绑定时，仍可查看已明确授权的摘要。"
      />
      <section className="organization-section">
        <ReceivedReports workspace />
      </section>
    </>
  );
}
