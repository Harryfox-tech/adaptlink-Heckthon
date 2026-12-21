import { StudentDesktop } from "@/components/student/student-desktop";
import { requireStudentSession } from "@/lib/auth-server";

export default async function StudentDesktopPage() {
  const { studentId } = await requireStudentSession();
  return <StudentDesktop key={studentId} />;
}
