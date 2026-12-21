"use client";
import { useEffect, useState, type FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import {
  generateEnterpriseJobModel,
  saveEnterpriseJobModel,
} from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  WorkspaceEmpty,
  WorkspaceField,
  WorkspaceNotice,
  WorkspacePending,
} from "@/components/organization/workspace-feedback";
import { TagsInput } from "@/components/organization/workspace-controls";
import { EnterpriseJobPublisher } from "./job-publisher";

export function EnterpriseJobsCenterWorkbench({
  initialData,
}: {
  initialData: {
    templates: { name: string; dept: string; use_count: string }[];
    default_weights: Record<string, number>;
    default_required_skills: string[];
  };
}) {
  const [ownedJobs, setOwnedJobs] = useState<
    { title: string; description?: string; required_skills: string[] }[]
  >([]);
  useEffect(() => {
    const c = new AbortController();
    fetch("/api/v1/enterprise/jobs", { cache: "no-store", signal: c.signal })
      .then((r) => (r.ok ? r.json() : []))
      .then(setOwnedJobs)
      .catch(() => {});
    return () => c.abort();
  }, []);
  const [tab, setTab] = useState<"jobs" | "model">("jobs");
  const [jobName, setJobName] = useState("");
  const [department, setDepartment] = useState("");
  const [level, setLevel] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [skills, setSkills] = useState(
    initialData.default_required_skills.join("，"),
  );
  const [weights, setWeights] = useState(
    Object.entries(initialData.default_weights).map(([name, value]) => ({
      name,
      value: String(value),
    })),
  );
  const [description, setDescription] = useState("");
  const [summary, setSummary] = useState("");
  const [questions, setQuestions] = useState<string[]>([]);
  const [busy, setBusy] = useState<"generate" | "save" | null>(null);
  const [message, setMessage] = useState("");
  const [tone, setTone] = useState<"success" | "error" | "warning">("success");
  const [saveOnly, setSaveOnly] = useState(false);
  async function run(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    const keys = weights.map((row) => row.name.trim());
    if (
      weights.some(
        (row) =>
          !row.name.trim() ||
          !row.value.trim() ||
          !Number.isFinite(Number(row.value)) ||
          Number(row.value) < 0 ||
          Number(row.value) > 1,
      ) ||
      new Set(keys).size !== keys.length
    ) {
      setTone("error");
      setMessage("每个能力项需有独立名称，权重填写 0–1 的数字。");
      return;
    }
    if (!saveOnly && !description.trim()) {
      setTone("error");
      setMessage("请先说明岗位职责与要求，再生成能力模型。");
      return;
    }
    setBusy(saveOnly ? "save" : "generate");
    setMessage("");
    const requiredSkills = skills
      .split(/[,，、\n]/)
      .map((value) => value.trim())
      .filter(Boolean);
    const parsedWeights = Object.fromEntries(
      weights.map((row) => [row.name.trim(), Number(row.value)]),
    );
    try {
      const input = { jobName, department, level, workMode, requiredSkills };
      const result = saveOnly
        ? await saveEnterpriseJobModel(null, {
            ...input,
            weights: parsedWeights,
            summary,
            interviewQuestions: questions,
          })
        : await generateEnterpriseJobModel(null, {
            ...input,
            description,
            weightHints: parsedWeights,
          });
      setWeights(
        Object.entries(result.weights).map(([name, value]) => ({
          name,
          value: String(value),
        })),
      );
      setSkills(result.requiredSkills.join("，"));
      setSummary(result.summary);
      setQuestions(result.interviewQuestions);
      setTone(result.saved ? "success" : "warning");
      setMessage(
        result.saved
          ? saveOnly
            ? "岗位能力模型已保存。"
            : "能力模型已生成并保存，请核对建议内容。"
          : "模型内容已返回，但尚未确认保存。请保留内容并稍后重试。",
      );
    } catch {
      setTone("error");
      setMessage("岗位模型处理失败，请稍后重试。填写内容已保留。");
    } finally {
      setBusy(null);
    }
  }
  return (
    <div className="space-y-6">
      <div
        className="organization-tabs"
        role="tablist"
        aria-label="岗位工作方式"
      >
        <button
          type="button"
          id="jobs-tab"
          role="tab"
          aria-selected={tab === "jobs"}
          aria-controls="jobs-panel"
          tabIndex={tab === "jobs" ? 0 : -1}
          onKeyDown={(event) => {
            if (event.key === "ArrowRight") {
              setTab("model");
              document.getElementById("model-tab")?.focus();
            }
          }}
          onClick={() => setTab("jobs")}
        >
          在招职位{ownedJobs.length > 0 && ` ${ownedJobs.length}`}
        </button>
        <button
          type="button"
          id="model-tab"
          role="tab"
          aria-selected={tab === "model"}
          aria-controls="model-panel"
          tabIndex={tab === "model" ? 0 : -1}
          onKeyDown={(event) => {
            if (event.key === "ArrowLeft") {
              setTab("jobs");
              document.getElementById("jobs-tab")?.focus();
            }
          }}
          onClick={() => setTab("model")}
        >
          能力模型
        </button>
      </div>
      <div
        id="jobs-panel"
        role="tabpanel"
        aria-labelledby="jobs-tab"
        hidden={tab !== "jobs"}
      >
        <EnterpriseJobPublisher />
      </div>
      <div
        id="model-panel"
        role="tabpanel"
        aria-labelledby="model-tab"
        hidden={tab !== "model"}
      >
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_280px]">
          <form
            onSubmit={(event) => void run(event)}
            className="organization-section"
          >
            <div className="organization-section-head">
              <div>
                <h2>梳理岗位能力模型</h2>
                <p>
                  模型用于整理要求与面试问题，保存模型不会自动发布招聘岗位。
                </p>
              </div>
            </div>
            <fieldset disabled={!!busy} className="min-w-0 space-y-5">
              <div className="organization-form-grid">
                {[
                  ["model-job", "岗位名称", jobName, setJobName],
                  ["model-department", "所属部门", department, setDepartment],
                  ["model-level", "职级", level, setLevel],
                  ["model-mode", "工作方式", workMode, setWorkMode],
                ].map(([id, label, value, setter]) => (
                  <WorkspaceField
                    key={id as string}
                    id={id as string}
                    label={label as string}
                    required={id === "model-job"}
                  >
                    <Input
                      id={id as string}
                      required={id === "model-job"}
                      value={value as string}
                      onChange={(event) =>
                        (setter as (value: string) => void)(event.target.value)
                      }
                    />
                  </WorkspaceField>
                ))}
              </div>
              <WorkspaceField id="model-description" label="岗位职责与目标">
                <Textarea
                  id="model-description"
                  rows={5}
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                  placeholder="如：整理用户反馈，提出运营方案并验证效果。"
                />
              </WorkspaceField>
              <WorkspaceField id="model-skills" label="必备能力">
                <TagsInput
                  id="model-skills"
                  value={skills.split(/[,，]/).filter(Boolean)}
                  onChange={(v) => setSkills(v.join(","))}
                />
              </WorkspaceField>
              <details className="rounded-lg border border-border p-4">
                <summary className="cursor-pointer text-sm font-medium">
                  调整能力权重（选填）
                </summary>
                <p className="mt-2 text-xs leading-6 text-muted-foreground">
                  每项填写 0–1 的相对权重，也可让 AI 根据岗位描述生成。
                </p>
                <div className="mt-4 space-y-3">
                  {weights.map((row, index) => (
                    <div
                      key={index}
                      className="grid grid-cols-[minmax(0,1fr)_90px_36px] items-end gap-2"
                    >
                      <WorkspaceField
                        id={"weight-name-" + index}
                        label="能力项"
                      >
                        <Input
                          id={"weight-name-" + index}
                          value={row.name}
                          onChange={(event) =>
                            setWeights(
                              weights.map((item, i) =>
                                i === index
                                  ? { ...item, name: event.target.value }
                                  : item,
                              ),
                            )
                          }
                        />
                      </WorkspaceField>
                      <WorkspaceField id={"weight-value-" + index} label="权重">
                        <Input
                          id={"weight-value-" + index}
                          type="number"
                          min={0}
                          max={1}
                          step="any"
                          value={row.value}
                          onChange={(event) =>
                            setWeights(
                              weights.map((item, i) =>
                                i === index
                                  ? { ...item, value: event.target.value }
                                  : item,
                              ),
                            )
                          }
                        />
                      </WorkspaceField>
                      <button
                        type="button"
                        className="organization-remove !mt-0"
                        aria-label={"移除能力项 " + row.name}
                        onClick={() =>
                          setWeights(weights.filter((_, i) => i !== index))
                        }
                      >
                        <Trash2 size={16} />
                      </button>
                    </div>
                  ))}
                </div>
                <Button
                  className="mt-4"
                  type="button"
                  variant="outline"
                  onClick={() =>
                    setWeights([...weights, { name: "", value: "0.2" }])
                  }
                >
                  <Plus size={16} aria-hidden="true" />
                  添加能力项
                </Button>
              </details>
              <div className="organization-form-actions">
                <Button
                  type="submit"
                  onClick={() => setSaveOnly(false)}
                  disabled={!!busy}
                >
                  {busy === "generate" ? "生成中…" : "生成能力模型"}
                </Button>
                <Button
                  type="submit"
                  variant="outline"
                  onClick={() => setSaveOnly(true)}
                  disabled={!!busy}
                >
                  {busy === "save" ? "保存中…" : "保存当前模型"}
                </Button>
              </div>
            </fieldset>
            {busy && (
              <WorkspacePending>
                {busy === "generate"
                  ? "正在根据岗位要求生成模型…"
                  : "正在保存模型…"}
              </WorkspacePending>
            )}
            {message && (
              <div className="mt-4">
                <WorkspaceNotice tone={tone}>{message}</WorkspaceNotice>
              </div>
            )}
            {summary && (
              <section className="mt-6 space-y-4 border-t border-border pt-5">
                <h3 className="font-semibold">模型建议</h3>
                <p className="text-sm leading-7 text-muted-foreground">
                  {summary}
                </p>
                {questions.length > 0 && (
                  <>
                    <h3 className="font-semibold">面试追问草案</h3>
                    <ul className="list-disc space-y-2 pl-5 text-sm leading-7">
                      {questions.map((question) => (
                        <li key={question}>{question}</li>
                      ))}
                    </ul>
                  </>
                )}
              </section>
            )}
          </form>
          <aside className="organization-section">
            <h2>从已有岗位开始</h2>
            <p className="mt-2 text-sm leading-7 text-muted-foreground">
              选择本企业已有岗位，填入名称后继续整理要求。
            </p>
            {initialData.templates.length ? (
              <div className="mt-4 space-y-2">
                {initialData.templates.map((item) => (
                  <button
                    key={item.name}
                    type="button"
                    disabled={!!busy}
                    onClick={() => {
                      setJobName(item.name);
                      setDepartment(item.dept);
                      const source = ownedJobs.find(
                        (j) => j.title === item.name,
                      );
                      if (source) {
                        setDescription(source.description ?? "");
                        setSkills(source.required_skills.join(","));
                      }
                      document.getElementById("model-description")?.focus();
                    }}
                    className="block w-full rounded-lg border border-border p-3 text-left text-sm hover:bg-muted"
                  >
                    <strong className="block">{item.name}</strong>
                    <span className="mt-1 block text-xs text-muted-foreground">
                      {item.dept}
                    </span>
                  </button>
                ))}
              </div>
            ) : (
              <div className="mt-4">
                <WorkspaceEmpty
                  title="暂无可参考岗位"
                  description="先发布一个招聘岗位，或直接填写模型信息。"
                  scene="jobs"
                />
              </div>
            )}
          </aside>
        </div>
      </div>
    </div>
  );
}
