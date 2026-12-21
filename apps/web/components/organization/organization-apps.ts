import type { DesktopGroup } from "@/components/student/student-desktop";

export type OrganizationRole = "enterprise" | "school";

export const groups: Record<OrganizationRole, readonly DesktopGroup[]> = {
  school: [
    {
      title: "教务与专业建设",
      apps: [
        { title: "高校总览", href: "/school/overview", art: "overview", keywords: "高校工作台" },
        { title: "专业与课程", href: "/school/curriculum", art: "courses", keywords: "培养方案 产业需求" },
        { title: "决策复核", href: "/school/analytics", art: "ability", keywords: "分析" },
        { title: "权限治理", href: "/school/settings", art: "settings", keywords: "权限与治理 设置" },
      ],
    },
    {
      title: "学生与实践",
      apps: [
        { title: "训练摘要", href: "/school/training-reports", art: "report", keywords: "授权训练摘要" },
        { title: "实践项目", href: "/school/projects", art: "materials", keywords: "招募 发布项目" },
        { title: "校企协同", href: "/school/partnerships", art: "assistant", keywords: "合作" },
      ],
    },
    {
      title: "科研与成果转化",
      apps: [
        { title: "成果合作", href: "/school/transformation/dashboard", art: "lab" },
        { title: "发布成果", href: "/school/achievements/publish", art: "publish" },
        { title: "合作动态", href: "/school/park", art: "signals", keywords: "平台合作动态 园区" },
      ],
    },
  ],
  enterprise: [
    {
      title: "招聘管理",
      apps: [
        { title: "招聘总览", href: "/enterprise/overview", art: "overview", keywords: "企业工作台" },
        { title: "职位管理", href: "/enterprise/jobs", art: "jobs", keywords: "发布职位 岗位" },
        { title: "投递收件箱", href: "/enterprise/applications", art: "applications", keywords: "简历 候选人" },
        { title: "面试评价", href: "/enterprise/recruitment", art: "interview" },
      ],
    },
    {
      title: "人才与分析",
      apps: [
        { title: "训练摘要", href: "/enterprise/training-reports", art: "report", keywords: "授权训练摘要" },
        { title: "招聘统计", href: "/enterprise/recruitment-analytics", art: "ability" },
        { title: "产教适配", href: "/enterprise/analytics", art: "signals", keywords: "技能 产业需求" },
      ],
    },
    {
      title: "协作与管理",
      apps: [
        { title: "校企协同", href: "/enterprise/partnerships", art: "assistant", keywords: "合作" },
        { title: "发布需求", href: "/enterprise/demands/new", art: "publish", keywords: "发布技术需求" },
        { title: "权限治理", href: "/enterprise/settings", art: "settings", keywords: "权限与治理 设置" },
      ],
    },
  ],
};

export const apps = {
  school: groups.school.flatMap(group => group.apps),
  enterprise: groups.enterprise.flatMap(group => group.apps),
};
