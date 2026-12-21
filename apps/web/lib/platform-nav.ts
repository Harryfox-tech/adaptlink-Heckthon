import { PlatformRole } from "@/lib/types";
import {
  LayoutDashboard,
  BriefcaseBusiness,
  Inbox,
  ClipboardCheck,
  Users,
  FileText,
  ChartNoAxesCombined,
  Handshake,
  Lightbulb,
  Settings2,
  BookOpen,
  ListTodo,
  GraduationCap,
  LifeBuoy,
  FolderKanban,
  Upload,
  type LucideIcon,
} from "lucide-react";

export type PlatformNavItem = {
  label: string;
  href: string;
  shortLabel?: string;
  group?: string;
  icon?: LucideIcon;
  unavailable?: boolean;
};

export const schoolWorkspaces = [
  {
    label: "教务与专业建设",
    description: "核对产业需求和培养方案，起草专业调整建议并复核决策。",
    href: "/school/curriculum",
    action: "进入专业与课程",
    icon: BookOpen,
  },
  {
    label: "就业与学生发展",
    description: "查看学生主动分享的训练摘要，了解能力表现与练习进展。",
    href: "/school/training-reports",
    action: "查看学生授权摘要",
    icon: GraduationCap,
  },
  {
    label: "校企与科研协作",
    description: "管理实践项目、校企协同需求和科研成果合作。",
    href: "/school/projects",
    action: "进入实践项目",
    icon: Handshake,
  },
] as const;

export const platformNavMap: Record<PlatformRole, PlatformNavItem[]> = {
  student: [
    { label: "学生首页", href: "/student/dashboard", shortLabel: "首页" },
    { label: "能力看板", href: "/student/profile", shortLabel: "能力" },
    {
      label: "成长模拟",
      href: "/student/simulators/growth",
      shortLabel: "成长",
    },
    { label: "求职模拟", href: "/student/simulators/job", shortLabel: "求职" },
    {
      label: "模拟历史",
      href: "/student/simulators/history",
      shortLabel: "历史",
    },
    { label: "岗位推荐", href: "/student/recommendations", shortLabel: "推荐" },
    { label: "投递中心", href: "/student/applications", shortLabel: "投递" },
    { label: "AI 助手", href: "/student/assistant", shortLabel: "助手" },
  ],
  enterprise: [
    {
      label: "招聘总览",
      href: "/enterprise/dashboard",
      group: "招聘",
      icon: LayoutDashboard,
    },
    {
      label: "职位",
      href: "/enterprise/jobs",
      group: "招聘",
      icon: BriefcaseBusiness,
    },
    {
      label: "投递收件箱",
      href: "/enterprise/applications",
      group: "招聘",
      icon: Inbox,
    },
    {
      label: "面试评价",
      href: "/enterprise/recruitment",
      group: "招聘",
      icon: ClipboardCheck,
    },
    {
      label: "人才池",
      href: "/enterprise/talent-pool",
      group: "招聘",
      icon: Users,
      unavailable: true,
    },
    {
      label: "授权训练摘要",
      href: "/enterprise/training-reports",
      group: "招聘",
      icon: FileText,
    },
    {
      label: "产教适配",
      href: "/enterprise/analytics",
      group: "协同",
      icon: ChartNoAxesCombined,
    },
    {
      label: "校企协同",
      href: "/enterprise/partnerships",
      group: "协同",
      icon: Handshake,
    },
    {
      label: "发布技术需求",
      href: "/enterprise/demands/new",
      group: "协同",
      icon: Lightbulb,
    },
    {
      label: "权限与治理",
      href: "/enterprise/settings",
      group: "设置",
      icon: Settings2,
    },
  ],
  school: [
    {
      label: "高校工作台",
      href: "/school/dashboard",
      icon: LayoutDashboard,
    },
    {
      label: "专业与课程",
      href: "/school/curriculum",
      group: schoolWorkspaces[0].label,
      icon: BookOpen,
    },
    {
      label: "决策复核",
      href: "/school/analytics",
      group: schoolWorkspaces[0].label,
      icon: ChartNoAxesCombined,
    },
    {
      label: "实践项目",
      href: "/school/projects",
      group: schoolWorkspaces[2].label,
      icon: ListTodo,
    },
    {
      label: "授权训练摘要",
      href: "/school/training-reports",
      group: schoolWorkspaces[1].label,
      icon: FileText,
    },
    {
      label: "学生画像",
      href: "/school/students",
      group: schoolWorkspaces[1].label,
      icon: Users,
      unavailable: true,
    },
    {
      label: "就业去向",
      href: "/school/employment",
      group: schoolWorkspaces[1].label,
      icon: GraduationCap,
      unavailable: true,
    },
    {
      label: "学生辅导",
      href: "/school/interventions",
      group: schoolWorkspaces[1].label,
      icon: LifeBuoy,
      unavailable: true,
    },
    {
      label: "校企协同",
      href: "/school/partnerships",
      group: schoolWorkspaces[2].label,
      icon: Handshake,
    },
    {
      label: "成果合作",
      href: "/school/transformation/dashboard",
      group: schoolWorkspaces[2].label,
      icon: FolderKanban,
    },
    {
      label: "发布成果",
      href: "/school/achievements/publish",
      group: schoolWorkspaces[2].label,
      icon: Upload,
    },
    {
      label: "权限与治理",
      href: "/school/settings",
      group: "设置",
      icon: Settings2,
    },
  ],
};

export const platformRoleName: Record<PlatformRole, string> = {
  student: "学生端",
  enterprise: "企业端",
  school: "高校端",
};
