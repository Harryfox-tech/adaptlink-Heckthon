import { StorylineSimulator } from "@/components/simulator/storyline-simulator";
import { practiceFocusSituation } from "@/lib/practice-setup";

export default async function JobSimulatorPage({ searchParams }: {
  searchParams: Promise<{ focus?: string; target?: string; kind?: string; jobId?: string }>;
}) {
  const values = await searchParams;
  const skill = typeof values.focus === "string" ? values.focus.trim().slice(0, 100) : "";
  const target = typeof values.target === "string" ? values.target.trim().slice(0, 100) : "";
  const situation = skill ? practiceFocusSituation({
    skill, kind: values.kind === "resume" ? "resume" : "observation", reason: "", source: "",
  }) : "";
  return (
    <StorylineSimulator
      title="面试练习"
      description="输入你的目标岗位，进行四轮定制面试。面试官会根据你的回答继续追问，最后给出整场反馈。"
      simulationType="job"
      defaultTarget={target}
      initialSituation={situation}
      jobId={typeof values.jobId === "string" ? values.jobId.slice(0,120) : undefined}
    />
  );
}
