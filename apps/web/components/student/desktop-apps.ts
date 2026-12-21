export function studentRecentAppKey(studentId: string) {
  return `adaptlink:last-student-app:${studentId}`;
}

export const STUDENT_DESKTOP = "/student/dashboard";

export const studentAppGroups = [
  {
    title: "我的成长",
    apps: [
      { href: "/student/overview", title: "成长总览", art: "overview" },
      { href: "/student/profile", title: "能力看板", art: "ability" },
      { href: "/student/career-card", title: "求职名片", art: "card" },
    ],
  },
  {
    title: "练习与复盘",
    apps: [
      { href: "/student/simulators/growth", title: "成长练习", art: "growth" },
      { href: "/student/simulators/job", title: "面试练习", art: "interview" },
      { href: "/student/simulators/lab", title: "能力训练室", art: "lab" },
      { href: "/student/simulators/history", title: "练习记录", art: "history" },
    ],
  },
  {
    title: "找机会",
    apps: [
      { href: "/student/recommendations", title: "发现岗位", art: "jobs" },
      { href: "/student/assistant", title: "链仔助手", art: "assistant" },
      { href: "/student/applications", title: "投递中心", art: "applications" },
    ],
  },
] as const;

export const studentApps = studentAppGroups.flatMap(({ apps }) => [...apps]);
export type StudentApp = (typeof studentAppGroups)[number]["apps"][number];

export const studentMaterialLinks = [
  { href: "/student/overview#resume", title: "简历与解析", art: "materials" },
  { href: "/student/career-card", title: "求职名片", art: "card" },
  { href: "/student/simulators/history", title: "训练与报告", art: "history" },
] as const;
