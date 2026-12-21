import {GrowthNotes} from "@/components/student/growth-notes";
import Link from "next/link";
import {ArrowUpRight} from "lucide-react";
import {getLatestStudentResult} from "@/lib/student-results";
import {getStudentAbilityTrend} from "@/lib/api/client";
import {requireStudentSession} from "@/lib/auth-server";
import {StudentPageHeader} from "@/components/student/student-page-header";
import {AbilityBoard} from "@/components/student/ability-board";
export default async function StudentProfilePage(){
  const {studentId,token}=await requireStudentSession();
  const [result,series]=await Promise.all([getLatestStudentResult(studentId,token),getStudentAbilityTrend(studentId,token)]);
  return <div className="space-y-6"><StudentPageHeader title="能力看板" description="探索你的表现，回到判断的依据，再把下一步变成一场属于你的训练。" image="profile"><Link className="student-primary" href="/student/simulators/lab">设计我的训练<ArrowUpRight size={16}/></Link><Link className="student-text-link" href="/student/simulators/history">查看练习记录</Link><Link className="student-text-link" href="/student/career-card">我的求职名片</Link></StudentPageHeader><GrowthNotes key={studentId} owner={studentId}/><AbilityBoard legacy={result} series={series}/></div>;
}
