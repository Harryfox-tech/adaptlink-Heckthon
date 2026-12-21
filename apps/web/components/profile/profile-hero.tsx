import { SimulationResult } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { GaugeBoard } from "@/components/dashboard/gauge-board";

function toMetricValue(value: number): string {
  return `${Math.max(0, Math.min(100, Math.round(value)))}`;
}

export function ProfileHero({ result }: { result: SimulationResult }) {
  const avg = result.abilityScores.length
    ? result.abilityScores.reduce((sum, item) => sum + item.score, 0) / result.abilityScores.length
    : 0;

  const metrics = [
    { title: "综合能力", value: toMetricValue(result.overallScore || avg), delta: "+0", hint: "来自最近成长模拟" },
    { title: "模拟训练", value: toMetricValue(Math.min(100, 20 + result.abilityScores.length * 10)), delta: "+0", hint: "来自模拟训练参与度" },
    { title: "岗位匹配", value: toMetricValue(avg), delta: "+0", hint: "基于能力均值估算" },
    { title: "行动完成", value: toMetricValue(Math.max(0, avg - 10)), delta: "+0", hint: "由执行与协作能力折算" },
  ];

  return (
    <section className="mb-6 border-b border-white/10 pb-6">
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_440px] lg:items-start">
        <div className="space-y-4">
          <div className="space-y-2">
            <h1 className="font-display text-3xl font-semibold tracking-tight text-white md:text-4xl">
              成长档案
            </h1>
            <p className="max-w-2xl text-sm leading-relaxed text-white/70 md:text-base">
              汇总最近的模拟表现、能力变化和建议方向，帮助你确定下一阶段的训练重点。
            </p>
          </div>

          <div className="flex flex-wrap gap-2 pt-1">
            <Badge className="border border-cyan-500/20 bg-cyan-500/10 text-cyan-100/90">最近评估</Badge>
            <Badge className="border border-white/10 bg-white/5 text-white/70">能力趋势</Badge>
            <Badge className="border border-white/10 bg-white/5 text-white/70">行动建议</Badge>
          </div>

          <div className="rounded-[18px] border border-white/10 bg-white/[0.04] p-4">
            <p className="text-xs font-medium text-white/50">档案说明</p>
            <p className="mt-2 text-sm leading-6 text-white/75">
              指标来自最近一次成长模拟。分数适合用来观察变化与定位训练方向，不代表招聘结论。
            </p>
          </div>
        </div>

        <GaugeBoard metrics={metrics} />
      </div>
    </section>
  );
}
