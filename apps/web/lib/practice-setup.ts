export const interviewExamples = [
  {
    id: "first-interview",
    title: "第一次实习面试",
    brief: "面试官问你为什么选择这个岗位。用一段相关经历说明动机与匹配点，并准备回答追问。",
  },
  {
    id: "project-contribution",
    title: "讲清项目里的个人贡献",
    brief: "面试官看到你简历上的团队项目，追问你亲自做了什么。说明一个具体判断、个人行动和可以核实的结果。",
  },
  {
    id: "pressure-followup",
    title: "应对连续追问",
    brief: "面试官质疑你的结果能否归因给自己的工作。先澄清口径，再说明证据、取舍和仍需验证的问题。",
  },
] as const;

export const growthExamples = [
  {
    id: "team",
    title: "小组合作出现分歧",
    brief: "小组成员对任务分工有不同意见，截止时间临近。先听取各方的顾虑，再提出可执行的分工与检查点。",
  },
  {
    id: "mentor",
    title: "向导师汇报学业计划",
    brief: "导师想了解本周进展和你需要的支持。说明已完成的工作、卡点以及希望导师确认的下一步。",
  },
  {
    id: "project",
    title: "平衡课程与项目进度",
    brief: "一门课程的作业和项目交付临近。梳理两个任务的约束，判断先做什么、需要与谁协调。",
  },
] as const;

export type GrowthTopic = typeof growthExamples[number]["id"];

export type PracticeFocus = {
  target_job: string | null;
  items: { skill: string; reason: string; kind: "resume" | "observation" | "job"; source: string }[];
};

export async function readPracticeFocus(signal?: AbortSignal, jobId?: string): Promise<PracticeFocus> {
  const query = jobId ? "?" + new URLSearchParams({ job_id: jobId }) : "";
  const response = await fetch("/api/v1/simulations/practice-focus" + query, { signal, cache: "no-store" });
  if (!response.ok) throw new Error("暂时无法读取技能建议");
  return response.json();
}

export function practiceFocusSituation(item: PracticeFocus["items"][number]) {
  if (item.kind === "job") {
    return `这个岗位要求${item.skill}。面试官追问你在哪个任务中用到它、具体做了什么，以及如何核实结果。`;
  }
  return item.kind === "resume"
    ? `面试官想知道你如何在实际任务中使用${item.skill}。请用自己做过的事，说明背景、个人行动及可核实的成果。`
    : `面试官希望了解你的${item.skill}能力。请独立选择一个真实例子，讲清你的判断、行动和证据，再回应追问。`;
}

export function interviewFocusHref(skill: string, targetJob?: string | null, kind?: string) {
  const params = new URLSearchParams({ focus: skill, kind: kind ?? "observation" });
  if (targetJob) params.set("target", targetJob);
  return "/student/simulators/job?" + params.toString();
}
