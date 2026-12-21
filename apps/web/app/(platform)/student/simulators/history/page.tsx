import { TrainingFollowup } from "@/components/student/training-followup";
import { getSimulationHistory } from "@/lib/api/client";
import { requireStudentSession } from "@/lib/auth-server";
import { SimulationHistoryTabs } from "@/components/simulator/simulation-history-tabs";
import { StudentPageHeader } from "@/components/student/student-page-header";

export default async function StudentSimulationHistoryPage() {
  const { studentId, token } = await requireStudentSession();
  const history = await getSimulationHistory(studentId, token);

  return (
    <div className="space-y-4">
      <StudentPageHeader
        title="模拟历史"
        description="回看每次成长与求职模拟的场景、得分和复盘结果，管理后续模拟会引用的关键经历。"
        image="history"
      />
      <TrainingFollowup detailed />
      <p className="text-sm text-slate-600">这里汇总成长剧情和面试练习。独立能力训练可在上方查看。</p>
      <SimulationHistoryTabs history={history} studentId={studentId} />
    </div>
  );
}
