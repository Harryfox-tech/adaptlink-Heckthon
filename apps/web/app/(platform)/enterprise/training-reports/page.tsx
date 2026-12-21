import { ReceivedReports } from "@/components/simulator/report-sharing";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
export default function TrainingReportsPage() {
  return (
    <>
      <OrganizationPageHeader
        title="授权训练摘要"
        description="阅读学生主动分享给本企业的有效报告。保留观察依据与帮助程度，不自动用于录用判断。"
      />
      <section className="organization-section">
        <ReceivedReports workspace />
      </section>
    </>
  );
}
