"use client";

import Link from "next/link";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import {
  ArrowDownToLine,
  Check,
  CircleAlert,
  FileJson,
  LoaderCircle,
  Play,
  RefreshCw,
  Upload,
} from "lucide-react";
import {
  DECISION_BASE,
  decisionApi,
  type DecisionState,
  type DecisionResult,
  type Plan,
  type Metrics,
} from "@/lib/decision";
import { Status } from "./workspace-controls";
import { WorkspaceLoading, WorkspaceNotice } from "./workspace-feedback";
import "./decision-workbench.css";

const percent = (value: number) => `${(value * 100).toFixed(1)}%`;
const number = (value: number) =>
  new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 1 }).format(value);
const runLabels: Record<string, string> = {
  queued: "等待执行",
  running: "正在计算",
  interrupted: "执行中断，可恢复",
  failed: "未完成，可恢复",
  completed: "计算完成，待业务确认",
  needs_review: "计算完成，需复核",
};
const phaseLabels: Record<string, string> = {
  queued: "任务已保存",
  evidence: "核对原文证据",
  optimization: "联合优化课程、方向与招生",
  simulation: "推进届别与四年情景",
  finished: "结果已保存",
};

export function DecisionWorkbench({
  disabled = false,
  readOnly = false,
  href = "/school/curriculum?tab=analysis",
}: {
  disabled?: boolean;
  readOnly?: boolean;
  href?: string;
}) {
  const [state, setState] = useState<DecisionState | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const uid = useId();
  const mounted = useRef(true);
  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const next = await decisionApi<DecisionState>("", { signal });
      if (!signal?.aborted && mounted.current) {
        setState(next);
        setError("");
      }
    } catch (e) {
      if (!signal?.aborted && mounted.current)
        setError(e instanceof Error ? e.message : "分析记录读取失败，请重试。");
    }
  }, []);
  useEffect(() => {
    mounted.current = true;
    const c = new AbortController();
    void refresh(c.signal);
    const listener = () => void refresh();
    window.addEventListener("adaptlink:adaptation-changed", listener);
    return () => {
      mounted.current = false;
      c.abort();
      window.removeEventListener("adaptlink:adaptation-changed", listener);
    };
  }, [refresh]);
  const active = ["running", "queued"].includes(state?.latest?.status ?? "");
  useEffect(() => {
    if (!active) return;
    const c = new AbortController();
    const timer = setInterval(() => void refresh(c.signal), 3000);
    return () => {
      clearInterval(timer);
      c.abort();
    };
  }, [active, refresh]);
  async function action(name: string, work: () => Promise<unknown>) {
    setBusy(name);
    setError("");
    setNotice("");
    try {
      await work();
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "操作未完成，请重试。");
    } finally {
      if (mounted.current) setBusy("");
    }
  }
  async function upload() {
    if (!file || !state || disabled) return;
    await action("upload", async () => {
      if (file.size > 2 * 1024 * 1024)
        throw new Error("参数文件超过 2 MB，请检查是否误选原始数据文件。");
      let configuration;
      try {
        configuration = JSON.parse(await file.text());
      } catch {
        throw new Error(
          "参数文件不是有效 JSON。已保留所选文件，请修正后重试。",
        );
      }
      await decisionApi("/configuration", {
        method: "PUT",
        body: JSON.stringify({ revision: state.revision, configuration }),
      });
      setNotice("分析口径已保存。现在可以核对缺失项，资料齐全后运行。");
      window.dispatchEvent(new Event("adaptlink:adaptation-changed"));
    });
  }
  async function start() {
    if (!state || disabled) return;
    await action("start", async () => {
      await decisionApi("/runs", {
        method: "POST",
        body: JSON.stringify({
          revision: state.revision,
          request_key: crypto.randomUUID(),
        }),
      });
      setNotice("分析请求已保存，正在读取执行进度。");
    });
  }
  const run = state?.latest;
  const result = run?.result;
  const blocked = disabled || !!busy || !state?.storage_available;
  return (
    <div className="decision-workbench" aria-busy={!!busy}>
      <div className="organization-section-head">
        <div>
          <h3>专业调整分析</h3>
          <p>原文证据 → 三维差距 → 联合方案 → 四年对照与风险</p>
        </div>
        <button
          className="organization-secondary"
          onClick={() => void refresh()}
          disabled={!!busy}
        >
          <RefreshCw size={14} aria-hidden="true" />
          重新读取
        </button>
      </div>
      {error && (
        <WorkspaceNotice tone="error">
          {error}
          <button
            className="organization-text-link"
            onClick={() => void refresh()}
          >
            重试读取
          </button>
        </WorkspaceNotice>
      )}
      {notice && <WorkspaceNotice tone="success">{notice}</WorkspaceNotice>}
      {!state && !error && <WorkspaceLoading />}
      {state && (
        <>
          {disabled && (
            <WorkspaceNotice tone="info">
              范围或约束有未保存修改，请先保存后再配置和运行。
            </WorkspaceNotice>
          )}
          {!readOnly && (
            <details className="decision-input-section" open={!result}>
              <summary>
                {result ? "查看与调整分析输入" : "补齐分析输入"}
              </summary>
              <section className="decision-inputs">
                <div className="decision-config">
                  <div>
                    <h4>
                      <FileJson size={16} aria-hidden="true" />
                      分析口径与边界
                    </h4>
                    <p>
                      技能词表、课程选项、方向容量和情景参数均须注明来源；不预填改革收益。
                    </p>
                  </div>
                  <div className="decision-config-links">
                    <a
                      className="organization-text-link"
                      href={`${DECISION_BASE}/configuration-template`}
                      download
                    >
                      <ArrowDownToLine size={14} aria-hidden="true" />
                      空白参数模板
                    </a>
                    <a
                      className="organization-text-link"
                      href={`${DECISION_BASE}/configuration-schema`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      字段规范
                    </a>
                  </div>
                  <div className="decision-upload">
                    <label htmlFor={`${uid}-config`}>
                      上传分析参数（JSON，最大 2 MB）
                      <input
                        id={`${uid}-config`}
                        type="file"
                        accept=".json,application/json"
                        disabled={blocked}
                        onChange={(event) =>
                          setFile(event.target.files?.[0] ?? null)
                        }
                      />
                    </label>
                    <button
                      className="organization-secondary"
                      disabled={blocked || !file}
                      onClick={() => void upload()}
                    >
                      {busy === "upload" ? (
                        <LoaderCircle
                          className="decision-spin"
                          size={15}
                          aria-hidden="true"
                        />
                      ) : (
                        <Upload size={15} aria-hidden="true" />
                      )}
                      保存参数
                    </button>
                  </div>
                  {state.configuration && (
                    <p className="decision-saved">
                      <Check size={14} aria-hidden="true" />
                      已保存 {String(state.configuration.base_year)} 年口径 ·{" "}
                      {Array.isArray(state.configuration.skills)
                        ? state.configuration.skills.length
                        : 0}{" "}
                      项技能 ·{" "}
                      {Array.isArray(state.configuration.courses)
                        ? state.configuration.courses.length
                        : 0}{" "}
                      门课程 ·{" "}
                      {Array.isArray(state.configuration.directions)
                        ? state.configuration.directions.length
                        : 0}{" "}
                      个方向
                    </p>
                  )}
                </div>
                <div className="decision-gate">
                  <div className="organization-section-head">
                    <h4>
                      {state.preflight.ready
                        ? "输入检查通过"
                        : "运行前还需补齐"}
                    </h4>
                    <Status
                      tone={state.preflight.ready ? "success" : "neutral"}
                    >
                      {state.preflight.ready
                        ? "可以运行"
                        : `${state.preflight.blockers.length} 项待处理`}
                    </Status>
                  </div>
                  {state.preflight.blockers.length > 0 ? (
                    <ul>
                      {state.preflight.blockers.map((b, i) => (
                        <li key={`${b.key}-${i}`}>
                          <CircleAlert size={15} aria-hidden="true" />
                          <span>{b.detail}</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p>
                      当前资料与参数通过结构校验。运行后仍需核对证据、评测与业务可行性。
                    </p>
                  )}
                  <div className="decision-actions">
                    <button
                      className="organization-primary"
                      onClick={() => void start()}
                      disabled={
                        blocked ||
                        !state.preflight.ready ||
                        active ||
                        run?.status === "queued"
                      }
                    >
                      <Play size={15} aria-hidden="true" />
                      {busy === "start" ? "正在提交…" : "运行四项分析"}
                    </button>
                    <Link
                      className="organization-text-link"
                      href={href.replace("tab=analysis", "tab=data")}
                    >
                      管理资料清单
                    </Link>
                  </div>
                </div>
              </section>
            </details>
          )}
          {run && (
            <section className="decision-run">
              <div className="organization-section-head">
                <div>
                  <h4>{runLabels[run.status] ?? run.status}</h4>
                  <p>
                    {phaseLabels[run.phase] ?? "读取执行记录"} ·{" "}
                    {new Date(run.updated_at).toLocaleString("zh-CN")}
                  </p>
                </div>
                {active && (
                  <LoaderCircle
                    className="decision-spin"
                    size={20}
                    aria-label="正在执行"
                  />
                )}
              </div>
              {(active || run.status === "queued") && (
                <div
                  className="decision-progress"
                  role="status"
                  aria-live="polite"
                >
                  {active
                    ? phaseLabels[run.phase]
                    : "任务已排队；若服务重启或队列暂满，可点击恢复。"}
                  {run.progress.total
                    ? ` · ${run.progress.done ?? 0} / ${run.progress.total}`
                    : ""}
                  {active && (
                    <progress
                      max={run.progress.total || 1}
                      {...(run.progress.total
                        ? { value: run.progress.done || 0 }
                        : {})}
                    />
                  )}
                </div>
              )}
              {run.error && (
                <WorkspaceNotice tone="error">{run.error}</WorkspaceNotice>
              )}
              {run.stale && (
                <WorkspaceNotice tone="info">
                  这是旧输入的结果。范围、资料或参数已经改变，请重新运行；导出内容仍对应原快照。
                </WorkspaceNotice>
              )}
              {!readOnly &&
                ["failed", "interrupted", "queued"].includes(run.status) && (
                  <button
                    className="organization-secondary"
                    disabled={blocked || run.stale}
                    onClick={() =>
                      void action("resume", () =>
                        decisionApi(`/runs/${run.id}/resume`, {
                          method: "POST",
                        }),
                      )
                    }
                  >
                    恢复已保存的任务
                  </button>
                )}
              {result && (
                <a
                  className="organization-secondary decision-export"
                  href={`${DECISION_BASE}/runs/${run.id}/export`}
                  download
                >
                  <ArrowDownToLine size={15} aria-hidden="true" />
                  导出报告、数据与复算脚本
                </a>
              )}
            </section>
          )}
          {!run && (
            <div className="decision-no-result">
              <p>尚无分析结果</p>
              <span>
                {readOnly
                  ? "先在工作台补齐真实资料与参数并运行，完成后会显示保存的对照结果。"
                  : "输入不完整时保留缺失清单，补齐后即可沿同一流程运行。"}
              </span>
              {readOnly && (
                <Link className="organization-text-link" href={href}>
                  进入分析工作台
                </Link>
              )}
            </div>
          )}
          {result && <Results result={result} />}
          {state.preflight.warnings.length > 0 && (
            <details className="decision-details">
              <summary>
                统计口径与限制（{state.preflight.warnings.length}）
              </summary>
              <ul>
                {state.preflight.warnings.map((w) => (
                  <li key={w}>{w}</li>
                ))}
              </ul>
            </details>
          )}
        </>
      )}
    </div>
  );
}

function Results({ result }: { result: DecisionResult }) {
  const [view, setView] = useState("gap");
  const [planIndex, setPlanIndex] = useState(result.selected_plan ?? 0);
  const [scenario, setScenario] = useState("baseline");
  const [metric, setMetric] = useState<
    "employment_rate" | "starting_salary" | "planned_skill_match"
  >("employment_rate");
  const plan = result.plans[planIndex];
  const rows =
    plan?.forecast?.rows.filter((r) => r.scenario === scenario) ?? [];
  const years = Array.from(new Set(rows.map((r) => r.year)));
  const labels = {
    employment_rate: "就业率",
    starting_salary: "起薪",
    planned_skill_match: "教学支持匹配",
  };
  return (
    <section className="decision-results">
      <div className="organization-tabs" aria-label="分析结果视图">
        {[
          ["gap", "差距分析"],
          ["design", "联合方案"],
          ["verify", "四年对照"],
          ["risk", "风险与证据"],
        ].map(([key, label]) => (
          <button
            key={key}
            aria-pressed={view === key}
            data-active={view === key}
            onClick={() => setView(key)}
          >
            {label}
          </button>
        ))}
      </div>
      {(view === "design" || view === "verify") && (
        <div className="decision-plan-select">
          <label>
            查看方案
            <select
              value={planIndex}
              onChange={(e) => setPlanIndex(Number(e.target.value))}
            >
              {result.plans.map((p, i) => (
                <option value={i} key={p.label}>
                  {p.label}
                  {p.identical_to != null ? "（与其他方案相同）" : ""}
                </option>
              ))}
            </select>
          </label>
          <Status tone={plan?.audit?.feasible ? "success" : "neutral"}>
            {plan?.audit?.feasible ? "边界复核通过" : "没有可核验方案"}
          </Status>
        </div>
      )}
      {view === "gap" && (
        <>
          <h4>现状的三维差距</h4>
          <dl className="decision-metrics">
            <div>
              <dt>技能教学支持缺口</dt>
              <dd>{percent(result.baseline.skill_gap)}</dd>
            </div>
            <div>
              <dt>方向分布差距</dt>
              <dd>{percent(result.baseline.direction_gap)}</dd>
            </div>
            <div>
              <dt>年毕业供给 / 可获得需求</dt>
              <dd>
                {number(result.baseline.scale.expected_graduates)} /{" "}
                {number(result.baseline.scale.accessible_openings)} 人
              </dd>
            </div>
          </dl>
          <p className="decision-note">
            教学支持来自课程内容证据与登记学时口径；招聘样本用于技能结构，年需求总量使用独立登记参数。
          </p>
          <GapTable metrics={result.baseline} />
        </>
      )}
      {view === "design" && (
        <>
          {plan?.audit ? (
            <>
              <h4>{plan.label}</h4>
              <p className="decision-note">
                求解器{plan.status === "optimal" ? "返回最优解" : "返回可行解"}{" "}
                · 相对间隙{" "}
                {plan.relative_gap == null
                  ? "未提供"
                  : percent(plan.relative_gap)}
                。以独立约束复核为准。
              </p>
              {plan.identical_to != null && (
                <p className="decision-note">
                  当前数据与边界下，与方案 {plan.identical_to + 1} 相同。
                </p>
              )}
              <div data-ui="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>课程</th>
                      <th>学时调整</th>
                      <th>学分调整</th>
                      <th>依据</th>
                    </tr>
                  </thead>
                  <tbody>
                    {plan.changes?.length ? (
                      plan.changes.map((c) => (
                        <tr key={c.course_id}>
                          <td data-label="课程">{c.course_id}</td>
                          <td data-label="学时调整">
                            {number(c.before.hours)} → {number(c.after.hours)}
                          </td>
                          <td data-label="学分调整">
                            {number(c.before.credits)} →{" "}
                            {number(c.after.credits)}
                          </td>
                          <td data-label="依据">{c.source}</td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={4}>当前方案保持原课程安排。</td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
              <h4>方向分流与招生</h4>
              <p className="decision-note">
                {result.admission_controller.rule} 当前使用{" "}
                {result.admission_controller.observed_year} 年就业率{" "}
                {percent(result.admission_controller.observed_employment_rate)}
                ，目标 {percent(result.admission_controller.reference_rate)}
                ；需求建议规模的反馈系数为{" "}
                {number(result.admission_controller.multiplier)}。
              </p>
              <div data-ui="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>方向</th>
                      <th>现状人数</th>
                      <th>方案人数</th>
                      <th>需求目标占比</th>
                    </tr>
                  </thead>
                  <tbody>
                    {plan.metrics?.directions.map((d) => (
                      <tr key={d.direction_id}>
                        <td data-label="方向">{d.direction}</td>
                        <td data-label="现状人数">
                          {
                            result.baseline.directions.find(
                              (b) => b.direction_id === d.direction_id,
                            )?.intake
                          }
                        </td>
                        <td data-label="方案人数">{d.intake}</td>
                        <td data-label="需求目标占比">
                          {percent(d.target_share)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <details className="decision-details">
                <summary>资源边界复核</summary>
                {plan.audit?.resources.map((r) => (
                  <p key={r.resource_id}>
                    {r.resource_id}：{number(r.used)} / {number(r.capacity)}{" "}
                    {r.unit} · {r.source}
                  </p>
                ))}
              </details>
            </>
          ) : (
            <p>{plan?.message || "没有可核验方案，未生成调整结果。"}</p>
          )}
        </>
      )}
      {view === "verify" && (
        <>
          {plan?.forecast ? (
            <>
              <div className="decision-chart-controls">
                <label>
                  外部情景
                  <select
                    value={scenario}
                    onChange={(e) => setScenario(e.target.value)}
                  >
                    <option value="pessimistic">悲观</option>
                    <option value="baseline">基准</option>
                    <option value="optimistic">乐观</option>
                  </select>
                </label>
                <label>
                  比较指标
                  <select
                    value={metric}
                    onChange={(e) => setMetric(e.target.value as typeof metric)}
                  >
                    {Object.entries(labels).map(([key, value]) => (
                      <option key={key} value={key}>
                        {value}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <p className="decision-note">{plan.forecast.interpretation}</p>
              <div className="decision-comparison">
                <div className="decision-legend">
                  <span>维持现状</span>
                  <span>调整方案</span>
                </div>
                {years.map((year) => {
                  const base = rows.find(
                    (r) => r.year === year && r.variant === "status_quo",
                  )!;
                  const proposed = rows.find(
                    (r) => r.year === year && r.variant === "plan",
                  )!;
                  const max =
                    metric === "starting_salary"
                      ? Math.max(1, ...rows.map((r) => r[metric]))
                      : 1;
                  return (
                    <div className="decision-year" key={year}>
                      <strong>{year}</strong>
                      <div>
                        {[base, proposed].map((r) => (
                          <div className="decision-bar-row" key={r.variant}>
                            <span
                              className={`decision-bar ${r.variant}`}
                              style={{
                                width: `${(Math.max(0, r[metric]) / max) * 100}%`,
                              }}
                            />
                            <span>
                              {metric === "starting_salary"
                                ? number(r[metric])
                                : percent(r[metric])}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
              <p className="decision-note">
                新招生首次影响毕业规模：
                {plan.forecast.first_new_admissions_graduation_year}{" "}
                年。起薪口径：{plan.forecast.salary_unit}。
              </p>
              <details className="decision-details">
                <summary>查看对照数据与时间回测</summary>
                <div data-ui="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>年份</th>
                        <th>方案</th>
                        <th>就业率</th>
                        <th>起薪</th>
                        <th>教学支持匹配</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((r) => (
                        <tr key={`${r.year}-${r.variant}`}>
                          <td data-label="年份">{r.year}</td>
                          <td data-label="方案">
                            {r.variant === "plan" ? "调整方案" : "维持现状"}
                          </td>
                          <td data-label="就业率">
                            {percent(r.employment_rate)}
                          </td>
                          <td data-label="起薪">{number(r.starting_salary)}</td>
                          <td data-label="教学支持匹配">
                            {percent(r.planned_skill_match)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {Object.entries(plan.forecast.backtests).map(([key, fit]) => (
                  <p key={key}>
                    {key === "employment_rate" ? "就业率" : "起薪"}：
                    {fit.method === "drift" ? "历史漂移" : "最后值基线"}；
                    {fit.candidates
                      .map(
                        (c) =>
                          `${c.method}，${c.folds.length} 次前向回测，MAE ${c.mae == null ? "不可计算" : number(c.mae)}`,
                      )
                      .join("；")}
                    。一年期回测不能证明四年精度。
                  </p>
                ))}
              </details>
            </>
          ) : (
            <p>未获得可行方案，未生成效果推演。</p>
          )}
        </>
      )}
      {view === "risk" && (
        <>
          <h4>风险与应对</h4>
          {result.risks.map((r) => (
            <details className="decision-details" key={r.id}>
              <summary>{r.trigger}</summary>
              <p>{r.impact}</p>
              <p>{r.action}</p>
              <p className="decision-note">
                负责：{r.owner} · 依据：{r.evidence}
              </p>
            </details>
          ))}
          <p className="decision-note">
            已保存 {result.evidence.length}{" "}
            条原文证据记录，完整引用、来源与行号随复算包导出。
          </p>
          {result.warnings.map((w) => (
            <p className="decision-note" key={w}>
              {w}
            </p>
          ))}
          {!result.baseline_audit.feasible && (
            <WorkspaceNotice tone="info">
              现状与登记边界存在冲突：
              {result.baseline_audit.violations.join("；")}
            </WorkspaceNotice>
          )}
        </>
      )}
    </section>
  );
}

function GapTable({ metrics }: { metrics: Metrics }) {
  return (
    <div data-ui="table-wrap">
      <table>
        <thead>
          <tr>
            <th>技能 / 方向</th>
            <th>计划教学支持</th>
            <th>支持学时 / 口径学时</th>
            <th>缺口</th>
          </tr>
        </thead>
        <tbody>
          {metrics.skills.map((skill) => (
            <tr key={`${skill.direction_id}-${skill.skill_id}`}>
              <td data-label="技能 / 方向">
                {skill.skill}
                <small>
                  {
                    metrics.directions.find(
                      (d) => d.direction_id === skill.direction_id,
                    )?.direction
                  }
                </small>
              </td>
              <td data-label="计划教学支持">
                <meter
                  min={0}
                  max={1}
                  value={skill.planned_coverage}
                  aria-label={`${skill.skill}计划教学支持`}
                />{" "}
                {percent(skill.planned_coverage)}
              </td>
              <td data-label="支持学时 / 口径学时">
                {number(skill.support_hours)} / {number(skill.required_hours)}
              </td>
              <td data-label="缺口">{percent(skill.gap)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
