"use client";
import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import type { EnterpriseApplication } from "@/lib/types";
import {
  getEnterpriseApplicationPackage,
  submitEnterpriseRecruitmentFeedback,
} from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useDebounced } from "@/components/organization/workspace-controls";
import {
  WorkspaceEmpty,
  WorkspaceField,
  WorkspaceNotice,
} from "@/components/organization/workspace-feedback";
const dimensions = [
  ["businessScore", "业务理解"],
  ["communicationScore", "协作沟通"],
  ["problemSolvingScore", "问题拆解"],
] as const;
const anchors = [
  "需大量提示，尚未形成完整思路",
  "能说明部分要点，依据不足",
  "能独立完成基本分析与表达",
  "论证清晰，能应对追问与约束",
  "深入验证假设，能迁移到新情境",
];
export function EnterpriseRecruitmentWorkbench({
  initialData,
  applications = [],
}: {
  initialData: {
    flow: unknown[];
    templates: { stage: string; ability: string; question: string }[];
  };
  applications?: EnterpriseApplication[];
}) {
  const [items, setItems] = useState(applications);
  const [selected, setSelected] = useState("");
  const [locked, setLocked] = useState(false);
  const [keyword, setKeyword] = useState("");
  const query = useDebounced(keyword);
  const [scores, setScores] = useState({
    businessScore: "",
    communicationScore: "",
    problemSolvingScore: "",
  });
  const [conclusion, setConclusion] = useState("");
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState(false);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  const [questions, setQuestions] = useState<string[]>([]);
  useEffect(() => {
    const id = new URLSearchParams(location.search).get("application_id");
    if (id) {
      setSelected(id);
      setLocked(true);
    }
  }, []);
  useEffect(() => {
    if (!selected) {
      setQuestions([]);
      return;
    }
    let active = true;
    getEnterpriseApplicationPackage(null, selected)
      .then((p) => {
        if (!active || !p) return;
        setQuestions(p.assessmentResult.recommendations);
        setItems((old) =>
          old.some((a) => a.applicationId === p.applicationId)
            ? old
            : [
                {
                  applicationId: p.applicationId,
                  studentId: p.studentId,
                  studentName: p.resumeAnalysis.extracted.candidateName,
                  jobId: p.jobId,
                  jobTitle: p.jobTitle,
                  company: p.company,
                  status: p.status,
                  appliedAt: p.submittedAt,
                },
                ...old,
              ],
        );
      })
      .catch(() => {
        if (active) setQuestions([]);
      });
    return () => {
      active = false;
    };
  }, [selected]);
  useEffect(() => {
    if (!query) return;
    const c = new AbortController();
    fetch(
      `/api/v1/enterprise/applications?keyword=${encodeURIComponent(query)}&limit=50`,
      { cache: "no-store", signal: c.signal },
    )
      .then((r) => (r.ok ? r.json() : null))
      .then((v) => {
        if (!v) return;
        const matches = v.items.map(
          (a: {
            application_id: string;
            student_id: string;
            student_name?: string;
            job_id?: string;
            job_title: string;
            company: string;
            status: string;
            applied_at: string;
          }) => ({
            applicationId: a.application_id,
            studentId: a.student_id,
            studentName: a.student_name,
            jobId: a.job_id,
            jobTitle: a.job_title,
            company: a.company,
            status: a.status,
            appliedAt: a.applied_at,
          }),
        );
        setItems((old) => [
          ...old.filter((a) => a.applicationId === selected),
          ...matches.filter(
            (a: EnterpriseApplication) => a.applicationId !== selected,
          ),
        ]);
      })
      .catch(() => {});
    return () => c.abort();
  }, [query, selected]);
  const item = items.find((a) => a.applicationId === selected);
  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    if (!item?.jobId || Object.values(scores).some((v) => !v)) {
      setFailed(true);
      setMessage("请选择投递记录，并完成三个维度的观察等级。");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const result = await submitEnterpriseRecruitmentFeedback(null, {
        candidateId: item.studentId,
        jobId: item.jobId,
        businessScore: Number(scores.businessScore) * 20,
        communicationScore: Number(scores.communicationScore) * 20,
        problemSolvingScore: Number(scores.problemSolvingScore) * 20,
        conclusion,
        draft,
      });
      setFailed(!result.saved);
      setMessage(
        result.saved
          ? `${draft ? "评价草稿" : "面试评价"}已保存 · ${new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })}`
          : "评价未保存，输入已保留。",
      );
    } catch {
      setFailed(true);
      setMessage("保存失败，请重试。填写内容已保留。");
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="organization-overview-grid">
      <form className="organization-section" onSubmit={submit}>
        <fieldset disabled={busy} className="space-y-5 min-w-0">
          <h2>本次面试观察</h2>
          {locked && item ? (
            <div className="flex justify-between items-center gap-3">
              <div>
                <strong>
                  {item.studentName || `候选人·${item.studentId.slice(-4)}`}
                </strong>
                <p className="text-xs text-muted-foreground">
                  {item.jobTitle} · {item.appliedAt.slice(0, 10)}
                </p>
              </div>
              <button
                type="button"
                className="organization-text-link"
                onClick={() => setLocked(false)}
              >
                更换投递
              </button>
            </div>
          ) : (
            <>
              <Input
                aria-label="搜索面试投递"
                placeholder="搜索候选人姓名或职位"
                value={keyword}
                onChange={(e) => setKeyword(e.target.value)}
              />
              {items.length ? (
                <WorkspaceField
                  id="feedback-application"
                  label="选择投递记录"
                  required
                >
                  <select
                    id="feedback-application"
                    required
                    value={selected}
                    onChange={(e) => {
                      setSelected(e.target.value);
                      setScores({
                        businessScore: "",
                        communicationScore: "",
                        problemSolvingScore: "",
                      });
                      setConclusion("");
                      setMessage("");
                    }}
                  >
                    <option value="">请选择</option>
                    {items
                      .filter(
                        (a) =>
                          a.applicationId === selected ||
                          (a.studentName + a.jobTitle + a.studentId)
                            .toLowerCase()
                            .includes(query.toLowerCase()),
                      )
                      .map((a) => (
                        <option key={a.applicationId} value={a.applicationId}>
                          {a.studentName || `候选人·${a.studentId.slice(-4)}`} ·{" "}
                          {a.jobTitle} · {a.appliedAt.slice(0, 10)}
                        </option>
                      ))}
                  </select>
                </WorkspaceField>
              ) : (
                <WorkspaceEmpty
                  title="尚无可评价的投递"
                  description="收到本企业职位投递后，可选择候选人记录评价。"
                  href="/enterprise/applications"
                  action="查看投递收件箱"
                />
              )}
            </>
          )}
          {dimensions.map(([key, label]) => (
            <fieldset key={key}>
              <legend className="text-sm font-medium mb-2">
                {label} <span className="text-red-700">*</span>
              </legend>
              <div className="organization-rating">
                {anchors.map((anchor, i) => (
                  <label
                    key={i}
                    title={anchor}
                    className={scores[key] === String(i + 1) ? "selected" : ""}
                  >
                    <input
                      type="radio"
                      required
                      name={key}
                      value={i + 1}
                      checked={scores[key] === String(i + 1)}
                      onChange={(e) =>
                        setScores({ ...scores, [key]: e.target.value })
                      }
                    />
                    <span>{i + 1}</span>
                  </label>
                ))}
              </div>
              <p className="text-xs text-muted-foreground mt-2">
                {scores[key]
                  ? anchors[Number(scores[key]) - 1]
                  : "选择已观察到的等级，未观察时保留空白。"}
              </p>
            </fieldset>
          ))}
          <WorkspaceField
            id="feedback-conclusion"
            label="评价依据与追问记录"
            hint="记录具体回答、个人贡献与待核实内容。"
          >
            <Textarea
              id="feedback-conclusion"
              rows={5}
              value={conclusion}
              onChange={(e) => setConclusion(e.target.value)}
              placeholder="如：能解释指标选择，但未提供验证过程。"
            />
          </WorkspaceField>
        </fieldset>
        <div className="organization-sticky-actions">
          <Button
            type="submit"
            variant="outline"
            disabled={busy || !item}
            onClick={() => setDraft(true)}
          >
            保存草稿
          </Button>
          <Button
            type="submit"
            disabled={busy || !item}
            onClick={() => setDraft(false)}
          >
            {busy ? "保存中…" : "保存面试评价"}
          </Button>
        </div>
        {message && (
          <p
            role={failed ? "alert" : "status"}
            className={
              failed
                ? "text-sm text-red-700 mt-3"
                : "text-xs text-muted-foreground mt-3"
            }
          >
            {message}
          </p>
        )}
        <p className="mt-4 text-xs text-muted-foreground">
          保存只记录本次观察，不自动改变录用状态。
        </p>
      </form>
      <aside className="organization-section !mt-0">
        <h2>追问问题参考</h2>
        <p className="mt-2 text-xs text-muted-foreground">
          {questions.length
            ? "来自所选投递的测评建议"
            : "通用问题，按实际面试情境选用"}
        </p>
        <ul className="mt-4 space-y-4 text-sm text-muted-foreground list-disc pl-4">
          {(questions.length
            ? questions
            : initialData.templates.length
              ? initialData.templates.map((t) => t.question)
              : [
                  "这项任务中哪些工作由你独立完成？",
                  "你的判断依据是什么，如何验证？",
                  "资源或目标变化时，你会怎样调整？",
                ]
          ).map((q) => (
            <li key={q}>{q}</li>
          ))}
        </ul>
        <details className="mt-6 text-xs text-muted-foreground">
          <summary className="cursor-pointer">查看等级参考</summary>
          <ol className="mt-3 space-y-3">
            {anchors.map((a, i) => (
              <li key={a}>
                {i + 1}：{a}
              </li>
            ))}
          </ol>
          <p className="mt-3">五级观察按 20、40、60、80、100 保存。</p>
        </details>
        <Link
          href="/enterprise/applications"
          className="organization-text-link mt-4"
        >
          返回投递收件箱
        </Link>
      </aside>
    </div>
  );
}
