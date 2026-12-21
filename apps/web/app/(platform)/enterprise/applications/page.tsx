import Link from "next/link";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { ApplicationsInbox } from "@/components/enterprise/applications-inbox";
export default function Page() {
  return (
    <>
      <OrganizationPageHeader
        title="投递收件箱"
        description="查看本企业职位收到的简历、测评与授权材料。"
      >
        <Link href="/enterprise/recruitment" className="organization-secondary">
          记录面试评价
        </Link>
      </OrganizationPageHeader>
      <ApplicationsInbox />
    </>
  );
}
