"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import {
  DATASET_LABELS,
  downloadPreparation,
  loadAdaptation,
  type AdaptationState,
} from "@/lib/adaptation";
import { Status } from "./workspace-controls";
import { DecisionWorkbench } from "./decision-workbench";
import {
  WorkspaceEmpty,
  WorkspaceLoading,
  WorkspaceNotice,
} from "./workspace-feedback";
export function AdaptationReview({
  employmentOnly = false,
}: {
  employmentOnly?: boolean;
}) {
  const [state, setState] = useState<AdaptationState | null>(null);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    setError("");
    loadAdaptation(c.signal)
      .then(setState)
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [retry]);
  if (error)
    return (
      <WorkspaceNotice tone="error">
        {error}
        <button
          className="organization-text-link"
          onClick={() => setRetry((v) => v + 1)}
        >
          重新读取
        </button>
      </WorkspaceNotice>
    );
  if (!state) return <WorkspaceLoading />;
  const href = "/school/curriculum?stage=verify&tab=data";
  if (employmentOnly) {
    const records = state.datasets.filter((d) => d.kind === "employment");
    return (
      <>
        <WorkspaceEmpty
          unavailable
          title="学生就业去向未开放"
          description="学校名册与学生跟踪记录尚未接入，暂不能查看学生个体就业去向。"
        />
        <section className="organization-section mt-6">
          <h2>已导入的专业就业汇总</h2>
          <p className="mt-2 text-sm text-muted-foreground">
            {records.length
              ? `已登记 ${records.length} 份资料、${records.reduce((a, d) => a + d.row_count, 0)} 条汇总记录，其中 ${records.filter((d) => d.scope_matches).reduce((a, d) => a + d.row_count, 0)} 条属于当前分析范围。`
              : "尚未导入专业就业汇总资料。"}
            汇总资料与学生个体跟踪分别管理。
          </p>
          <Link className="organization-text-link mt-3" href={href}>
            管理就业汇总资料
          </Link>
        </section>
      </>
    );
  }
  const stage = state.stages.find((s) => s.id === "verify");
  return (
    <div className="adaptation-review space-y-4">
      <section className="organization-section">
        <div className="organization-section-head">
          <div>
            <h2>{state.scope.major || "尚未建立分析范围"}</h2>
            <p>
              {[
                state.scope.organization,
                state.scope.region,
                state.scope.period,
                state.scope.curriculum_version,
              ]
                .filter(Boolean)
                .join(" · ") || "先在专业与课程工作台保存范围。"}{" "}
              · v{state.revision}
            </p>
          </div>
          <button
            className="organization-secondary"
            onClick={() =>
              downloadPreparation(state, state.scope, state.constraints, false)
            }
          >
            导出准备记录
          </button>
        </div>
        <p className="text-sm text-muted-foreground">
          {state.scope.objective || "尚未设置分析目标"}
        </p>
        <Link
          className="organization-text-link mt-3"
          href="/school/curriculum?stage=verify&tab=scope"
        >
          编辑范围与约束
        </Link>
      </section>
      <section className="organization-section">
        <div className="organization-section-head">
          <h2>复核资料</h2>
          <Link className="organization-text-link" href={href}>
            补充资料
          </Link>
        </div>
        {(stage?.required_datasets ?? []).map((k) => {
          const check = state.checks.find((c) => c.key === k);
          return (
            <div key={k} className="organization-list-row">
              <div>
                <strong>{DATASET_LABELS[k]}</strong>
                <p>{check?.detail}</p>
              </div>
              <Status tone={check?.status === "ready" ? "success" : "neutral"}>
                {check?.status === "ready"
                  ? "已接入"
                  : check?.status === "needs_review"
                    ? "范围变化，待核对"
                    : "待补资料"}
              </Status>
            </div>
          );
        })}
      </section>
      <section className="organization-section">
        <h2>约束摘要</h2>
        <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
          {Object.entries({
            课程学分上限: state.constraints.credit_limit ?? "未设定",
            招生调整上限:
              state.constraints.enrollment_change_limit == null
                ? "未设定"
                : `${state.constraints.enrollment_change_limit}%`,
            师资安排: state.constraints.faculty || "未填写",
            先修关系: state.constraints.prerequisites || "未填写",
            资源边界: state.constraints.resources || "未填写",
            方向规则: state.constraints.direction_rules || "未填写",
          }).map(([k, v]) => (
            <div key={k}>
              <dt className="text-xs text-muted-foreground">{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section className="organization-section">
        <div className="organization-section-head">
          <h2>最近执行记录</h2>
          <Link
            className="organization-text-link"
            href="/school/curriculum?stage=verify&tab=records"
          >
            全部记录
          </Link>
        </div>
        {state.events.length ? (
          [...state.events]
            .reverse()
            .slice(0, 4)
            .map((e) => (
              <div key={e.id} className="organization-list-row">
                <div>
                  <strong>{e.action}</strong>
                  <p>{e.detail}</p>
                </div>
                <time className="text-xs text-muted-foreground">
                  {new Date(e.created_at).toLocaleDateString("zh-CN")}
                </time>
              </div>
            ))
        ) : (
          <p className="text-sm text-muted-foreground">还没有执行记录。</p>
        )}
      </section>
      <section className="organization-section"><DecisionWorkbench readOnly /></section>
    </div>
  );
}
