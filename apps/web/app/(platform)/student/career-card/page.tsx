import Link from "next/link";
import { CareerCardEditor } from "@/components/profile/career-card-editor";
import { StudentPageHeader } from "@/components/student/student-page-header";
import { requireStudentSession } from "@/lib/auth-server";
import { getCareerCard } from "@/lib/api/client";

export default async function CareerCardPage() {
  const { token, user } = await requireStudentSession();
  const card = await getCareerCard(token).catch(() => null);
  return <div className="space-y-6">
    <StudentPageHeader title="我的求职名片" description="把求职方向、技能和真实项目放在一张名片里。" image="profile">
      <Link className="student-text-link" href="/student/profile">返回能力看板</Link>
    </StudentPageHeader>
    {card ? <CareerCardEditor name={user.display_name} initial={card} /> :
      <section className="student-section" role="alert"><p>暂时无法读取名片。</p><Link className="student-text-link" href="/student/career-card">重新加载</Link></section>}
  </div>;
}
