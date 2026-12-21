import { StorylineSimulator } from "@/components/simulator/storyline-simulator";

export default function GrowthSimulatorPage() {
  return (
    <StorylineSimulator
      title="成长练习"
      description="把日常生活、校园协作和学业规划带进剧情，练习自己的判断与行动。"
      simulationType="growth"
      defaultTarget="成为能独立带队的校园项目负责人"
    />
  );
}
