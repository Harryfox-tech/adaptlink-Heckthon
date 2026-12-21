import { DashboardMetric } from "@/lib/types";
import { Badge } from "@/components/ui/badge";

export function PageHero({
  title,
  description,
  tags,
  metrics = [],
  headingLevel = 1,
}: {
  title: string;
  description: string;
  tags?: string[];
  metrics?: DashboardMetric[];
  headingLevel?: 1 | 2;
}) {
  const Heading = headingLevel === 2 ? "h2" : "h1";
  return (
    <section className="data-card overflow-hidden">
      <div className="grid gap-6 p-5 md:p-7">
        <div>
          <Heading className="font-display text-2xl font-semibold tracking-tight text-white md:text-3xl">{title}</Heading>
          <p className="mt-3 max-w-[65ch] text-sm leading-relaxed text-white/70 md:text-base">{description}</p>
          {tags?.length ? (
            <div className="mt-4 flex flex-wrap gap-2">
              {tags.map((tag) => (
                <Badge key={tag} variant="outline">
                  {tag}
                </Badge>
              ))}
            </div>
          ) : null}
        </div>

        {metrics.length > 0 ? (
          <div className="grid grid-cols-2 gap-3 border-t border-white/10 pt-5 lg:grid-cols-4">
            {metrics.slice(0, 4).map((metric) => (
              <div key={metric.title} className="metric-tile">
                <p className="text-xs text-white/70">{metric.title}</p>
                <p className="mt-2 font-display text-xl font-semibold tabular-nums text-white md:text-2xl">{metric.value}</p>
                <p className="mt-1 text-xs text-white/65">
                  <span className="tabular-nums text-cyan-200/90">{metric.delta}</span> · {metric.hint}
                </p>
              </div>
            ))}
          </div>
        ) : null}
      </div>
    </section>
  );
}
