import { StudentSessionProvider } from "@/components/student/student-session-provider";
import { requireStudentSession } from "@/lib/auth-server";
import { StudentShell } from "@/components/student/student-shell";
import "./student.css";

export default async function StudentLayout({ children }: { children: React.ReactNode }) {
  const { studentId, user } = await requireStudentSession();

  return (
    <StudentSessionProvider studentId={studentId}>
      <StudentShell user={user}>{children}</StudentShell>
    </StudentSessionProvider>
  );
}
