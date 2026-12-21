import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { AdaptationReview } from "@/components/organization/adaptation-review";
export default function Page() {
  return (
    <>
      <OrganizationPageHeader
        title="决策复核"
        description="核对分析范围、资料来源、约束和执行记录。"
      />
      <AdaptationReview />
    </>
  );
}
