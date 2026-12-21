"use client";

import { type MarketResult, type SkillDecision, type SkillFocus } from "@/lib/research";
import { JobSkillAnalysis } from "./job-skill-analysis";

const percent = (value: number) => (value * 100).toFixed(1) + "%";
const points = (value: number) => (value * 100).toFixed(2);

export function SkillDecisionPanel({ decision, result, digest, open, onPlan }: {
  decision: SkillDecision; result: MarketResult; digest: string; open: (source: string, page: number) => void;
  onPlan?: (focus?: SkillFocus[]) => void;
}) {
  const { plan, forecast, review_portfolio: audit } = decision;
  const labels = new Map(result.skills.map(s => [s.id, s.label]));
  const priority = decision.course_priorities;

  return <section aria-label="岗位技能与培养诊断" className="research-evidence">
    <div className="research-result-head">
      <div><h4>岗位技能与培养诊断</h4><p>{plan.major} · {plan.version}级 · {plan.program_type}</p></div>
      {onPlan && <button type="button" className="research-primary" onClick={() => onPlan()}>按本次诊断设计调整方案</button>}
    </div>
    <h5>优先核查哪三项大纲证据？</h5>
    {audit.chosen.length ? <>
      <ol>{audit.chosen.map(c => <li key={c.id}><strong>{labels.get(c.id)}</strong> · 新增触达 {c.additional.toLocaleString()} 条招聘信息</li>)}</ol>
      <p>合计触达 {audit.covered.toLocaleString()} / {result.count.toLocaleString()} 条。按单项频次选择{audit.baseline.map(s => labels.get(s)).join("、")}，触达 {audit.baseline_covered.toLocaleString()} 条。</p>
      <p className="research-note">优先核查缺少同码大纲和校方毕业要求映射的技能。每次选择能触达最多额外招聘信息的一项。此处衡量核查范围，教学效果需用课程考核验证。</p>
      {audit.folds.length > 0 && <details className="research-details"><summary>用前两年选出三项，下一年能覆盖多少？</summary>
        <p>固定本版培养方案，逐年留出招聘信息。每项结果均按去重记录计数。</p>
        <ul>{audit.folds.map(f => <li key={f.year}>{f.year} 年 · {f.chosen.map(s => labels.get(s)).join("、") || "无可选项"} · 触达 {f.covered} / {f.n} 条，单项频次基线 {f.baseline_covered} / {f.n} 条</li>)}</ul>
      </details>}
    </> : <p>当前样本没有可排序的大纲复核项。</p>}
    <details className="research-details"><summary>哪些技能经常出现在同一条招聘信息里？</summary>
      <p>按年份和岗位组分别估计两项技能独立出现时的期望条数，再与实际共同提及数比较。展示观察至少10条、预期至少5条且观察高于预期的前十组，按超出预期的条数排序。</p>
      {decision.pairs.length ? <ul>{decision.pairs.map(p => <li key={p.a + ":" + p.b}><strong>{labels.get(p.a)} × {labels.get(p.b)}</strong> · 实际 {p.count} 条，预期 {p.expected.toFixed(1)} 条，相当于预期的 {p.lift.toFixed(2)} 倍</li>)}</ul> : <p>此范围没有达到展示条件的技能组合。</p>}
    </details>
    <details className="research-details"><summary>需求预测与逐年回测</summary>
      {forecast.target_year ? <>
        <p>使用 {forecast.years.join("、")} 年数据，对 {forecast.target_year} 年同范围招聘信息的技能提及比例作一年期预测。当前方法为{forecast.method && {last:"沿用上年比例", pooled:"合并最近两年记录", ridge:"正则化年度趋势"}[forecast.method]}。</p>
        <table><thead><tr><th>留出年</th><th>招聘信息</th><th>选模误差</th><th>上年基线</th><th>两年合并</th><th>正则趋势</th></tr></thead><tbody>
          {forecast.folds.map(f => <tr key={f.year}><td data-label="留出年">{f.year}</td><td data-label="招聘信息">{f.n}</td><td data-label="选模误差">{points(f.mae)}</td><td data-label="上年基线">{points(f.baseline_mae)}</td><td data-label="两年合并">{points(f.pooled_mae)}</td><td data-label="正则趋势">{points(f.ridge_mae)}</td></tr>)}
        </tbody></table>
        <p className="research-note">单位为百分点，各词表技能等权。预测每个留出年之前只用更早年份的误差选择方法，首轮采用上年基线。</p>
      </> : <p>预测至少需要连续三个完整年份，且每年在当前范围内有30条招聘信息。可扩大年份或岗位范围。</p>}
    </details>
    <details className="research-details"><summary>逐项核查课程与需求（{priority.length}项）</summary>
      {priority.map(r => <details className="research-details" key={r.id}><summary>{r.label} · 本期 {percent(r.observed)}{r.predicted !== null && " · 次年预测 " + percent(r.predicted)}</summary>
        <p>{r.action}。课程标题命中 {r.title_count} 门。</p>
        {r.title_example && <button className="research-source" type="button" onClick={() => open(r.title_example!.source_id, r.title_example!.page)}>{r.title_example.name} · 原件第 {r.title_example.page} 页</button>}
        {r.mapped_rows > 0 && <p>校方原件有 {r.mapped_rows} 行课程或课程组关联到相关毕业要求。可抽查以下原件。</p>}
        {r.official.map(s => <button className="research-source" type="button" key={s.course + s.page} onClick={() => open(s.source_id, s.page)}>{s.course} → {s.outcomes.join("、")} · 第 {s.page} 页</button>)}
        {r.syllabus.map(s => <button className="research-source" type="button" key={s.source_id + s.page + s.quote} onClick={() => open(s.source_id, s.page)}>{s.course_ids.join("、")} · 大纲第 {s.page} 页 · {s.quote}</button>)}
      </details>)}
    </details>
    <JobSkillAnalysis digest={digest} scope={result.scope} priority={priority} open={open} onPlan={onPlan} />
  </section>;
}
