import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { AdaptationReview } from "@/components/organization/adaptation-review";
export default function Page() {
  return (
    <>
      <OrganizationPageHeader
        title="就业去向"
        description="区分学生个体去向与专业就业汇总资料。"
      />
      <AdaptationReview employmentOnly />
    </>
  );
}
