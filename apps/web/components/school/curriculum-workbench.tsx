"use client";
import { useEffect, useState, type FormEvent } from "react";
import { Plus, Trash2 } from "lucide-react";
import { optimizeSchoolCurriculum } from "@/lib/api/client";
import { useAdaptationScope } from "@/components/organization/adaptation-workspace";
import { Status } from "@/components/organization/workspace-controls";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  WorkspaceEmpty,
  WorkspaceNotice,
  WorkspacePending,
} from "@/components/organization/workspace-feedback";
type Row = {
  course: string;
  ability: string;
  contribution: string;
  market: string;
  credits?: number | null;
  semester?: string;
  source?: string;
};
export function SchoolCurriculumWorkbench({
  initialData,
}: {
  initialData: { map_rows: Row[]; optimize_suggestions: string[] };
}) {
  const [restorable, setRestorable] = useState<{
    rows: Row[];
    decisions: Record<string, string>;
  } | null>(null);
  const context = useAdaptationScope();
  const [rows, setRows] = useState<Row[]>(initialData.map_rows.slice(0, 100));
  const [mappingFeedback, setMappingFeedback] = useState(
    initialData.map_rows.length > 100
      ? "已载入前 100 门课程，原计划保持完整。"
      : "",
  );
  const [imported, setImported] = useState<Row[]>([]);
  const [importError, setImportError] = useState("");
  const [enabled, setEnabled] = useState(false);
  const [suggestions, setSuggestions] = useState(
    initialData.optimize_suggestions,
  );
  const [decisions, setDecisions] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const c = new AbortController();
    fetch("/api/v1/organization/adaptation/capabilities", { signal: c.signal })
      .then((r) => (r.ok ? r.json() : null))
      .then((v) => setEnabled(Boolean(v?.curriculum_suggestions)))
      .catch(() => setEnabled(false));
    return () => c.abort();
  }, []);
  useEffect(() => {
    const c = new AbortController();
    fetch("/api/v1/organization/adaptation/curriculum-records", {
      cache: "no-store",
      signal: c.signal,
    })
      .then(async (r) => {
        if (!r.ok)
          throw new Error("导入课程读取失败。请重试，手动输入仍保留。");
        return r.json();
      })
      .then((v) => {
        setImported(
          v.items.map(
            (i: {
              course_name: string;
              learning_outcomes: string;
              credits?: number;
              semester?: string;
              source_name: string;
            }) => ({
              course: i.course_name,
              ability: i.learning_outcomes,
              credits: i.credits,
              semester: i.semester,
              source: i.source_name,
              contribution: "",
              market: "",
            }),
          ),
        );
        setImportError("");
      })
      .catch((e) => {
        if (!c.signal.aborted) setImportError(e.message);
      });
    return () => c.abort();
  }, [context?.state?.revision, retry]);
  const draftKey = context?.state
    ? `adaptlink:curriculum-map:${context.state.owner_id}:${context.scope.major}:${context.scope.curriculum_version}`
    : "";
  useEffect(() => {
    if (!draftKey) return;
    try {
      const value = JSON.parse(localStorage.getItem(draftKey) || "null");
      if (
        value &&
        Array.isArray(value.rows) &&
        value.rows.length <= 100 &&
        value.rows.every(
          (r: Row) =>
            typeof r.course === "string" &&
            typeof r.ability === "string" &&
            typeof r.contribution === "string" &&
            typeof r.market === "string",
        )
      )
        setRestorable({ rows: value.rows, decisions: value.decisions || {} });
    } catch {
      /* Keep the server-owned plan available. */
    }
  }, [draftKey]);
  useEffect(() => {
    if (!draftKey || restorable || !rows.length || rows.length > 100) return;
    const timer = setTimeout(() => {
      try {
        localStorage.setItem(draftKey, JSON.stringify({ rows, decisions }));
      } catch {
        /* In-memory editing remains available. */
      }
    }, 400);
    return () => clearTimeout(timer);
  }, [draftKey, rows, decisions, restorable]);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!context || busy) return;
    const { scope, constraints } = context;
    if (
      !scope.major ||
      !scope.objective ||
      !rows.length ||
      rows.some((r) => !r.course.trim() || !r.ability.trim())
    ) {
      setFailed(true);
      setMessage("请先设置专业和分析目标，再补齐课程名称与对应能力。");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      const result = await optimizeSchoolCurriculum({
        major: scope.major,
        objective: scope.objective,
        contextNote: JSON.stringify(constraints),
        currentRows: rows,
      });
      setSuggestions(result.optimizeSuggestions);
      setFailed(false);
      setMessage(
        result.verified ? "建议已保存并核验。" : "已收到建议，保存结果待核验。",
      );
    } catch (e) {
      setFailed(true);
      setMessage(e instanceof Error ? e.message : "建议生成失败，输入已保留。");
    } finally {
      setBusy(false);
    }
  }
  function addImported() {
    const key = (row: Row) =>
      JSON.stringify([
        row.course.trim(),
        row.ability.trim(),
        row.semester?.trim() ?? "",
        row.source?.trim() ?? "",
      ]);
    const seen = new Set(rows.map(key));
    const unique: Row[] = [];
    let duplicates = 0;
    for (const row of imported) {
      const value = key(row);
      if (seen.has(value)) {
        duplicates++;
        continue;
      }
      seen.add(value);
      unique.push(row);
    }
    const additions = unique.slice(0, Math.max(0, 100 - rows.length));
    setRows([...rows, ...additions]);
    setMappingFeedback(
      `已加入 ${additions.length} 门，跳过 ${duplicates} 条重复记录，${unique.length - additions.length} 门因 100 门上限未加入。导入源资料保持完整。`,
    );
  }
  return (
    <form onSubmit={submit} className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3>课程与能力映射（{rows.length}/100）</h3>
          <p className="text-xs text-muted-foreground">
            {context?.scope.major || "尚未设置专业"} ·{" "}
            {context?.scope.objective || "请在范围标签填写分析目标"}
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          disabled={busy || rows.length >= 100}
          aria-describedby="curriculum-capacity"
          onClick={() =>
            setRows((current) =>
              current.length >= 100
                ? current
                : [
                    ...current,
                    {
                      course: "",
                      ability: "",
                      contribution: "",
                      market: "",
                      source: "手动录入",
                    },
                  ],
            )
          }
        >
          <Plus size={14} />
          添加课程
        </Button>
      </div>
      <p id="curriculum-capacity" className="text-xs text-muted-foreground">
        单份映射最多 100 门课程；达到上限后可先移除课程再调整。
      </p>
      {mappingFeedback && (
        <p role="status" className="text-xs text-muted-foreground">
          {mappingFeedback}
        </p>
      )}
      {restorable && (
        <WorkspaceNotice>
          发现本账号在此专业版本的映射草稿。
          <button
            type="button"
            className="organization-text-link"
            onClick={() => {
              setRows(restorable.rows);
              setDecisions(restorable.decisions);
              setRestorable(null);
            }}
          >
            恢复映射草稿
          </button>
          <button
            type="button"
            className="organization-text-link"
            onClick={() => {
              localStorage.removeItem(draftKey);
              setRestorable(null);
            }}
          >
            丢弃草稿
          </button>
        </WorkspaceNotice>
      )}
      {importError && (
        <WorkspaceNotice tone="error">
          {importError}
          <button
            type="button"
            className="organization-text-link"
            onClick={() => setRetry((v) => v + 1)}
          >
            重新读取
          </button>
        </WorkspaceNotice>
      )}
      {imported.length > 0 && (
        <WorkspaceNotice>
          当前范围有 {imported.length} 条导入课程。
          <button
            type="button"
            className="organization-text-link"
            disabled={busy || rows.length >= 100}
            aria-describedby="curriculum-capacity"
            onClick={addImported}
          >
            加入映射草稿
          </button>
        </WorkspaceNotice>
      )}
      {!rows.length ? (
        <WorkspaceEmpty
          title="还没有课程映射"
          description="导入课程资料后加入映射草稿，或手动添加课程。"
        />
      ) : (
        <div data-ui="table-wrap">
          <table>
            <thead>
              <tr>
                <th>课程名称 *</th>
                <th>学分</th>
                <th>学期</th>
                <th>对应能力 *</th>
                <th>来源</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  <td>
                    <Input
                      aria-label={`课程 ${i + 1} 名称`}
                      required
                      maxLength={160}
                      value={r.course}
                      onChange={(e) =>
                        setRows(
                          rows.map((v, k) =>
                            k === i ? { ...v, course: e.target.value } : v,
                          ),
                        )
                      }
                    />
                  </td>
                  <td data-label="学分">
                    <Input
                      aria-label={`课程 ${i + 1} 学分`}
                      className="min-w-[64px]"
                      type="number"
                      min={0}
                      max={500}
                      step="0.5"
                      value={r.credits ?? ""}
                      onChange={(e) =>
                        setRows(
                          rows.map((v, k) =>
                            k === i
                              ? {
                                  ...v,
                                  credits:
                                    e.target.value === ""
                                      ? null
                                      : Number(e.target.value),
                                }
                              : v,
                          ),
                        )
                      }
                    />
                  </td>
                  <td data-label="学期">
                    <Input
                      aria-label={`课程 ${i + 1} 学期`}
                      value={r.semester ?? ""}
                      onChange={(e) =>
                        setRows(
                          rows.map((v, k) =>
                            k === i ? { ...v, semester: e.target.value } : v,
                          ),
                        )
                      }
                    />
                  </td>
                  <td data-label="对应能力">
                    <Input
                      aria-label={`课程 ${i + 1} 对应能力`}
                      required
                      maxLength={2000}
                      value={r.ability}
                      onChange={(e) =>
                        setRows(
                          rows.map((v, k) =>
                            k === i ? { ...v, ability: e.target.value } : v,
                          ),
                        )
                      }
                    />
                  </td>
                  <td className="text-xs text-muted-foreground">
                    {r.source || "手动录入"}
                  </td>
                  <td>
                    <button
                      type="button"
                      className="organization-remove !mt-0"
                      aria-label={`移除课程 ${r.course || i + 1}`}
                      onClick={() => setRows(rows.filter((_, k) => k !== i))}
                    >
                      <Trash2 size={14} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="organization-form-actions curriculum-mapping-actions">
        <Button
          disabled={busy || !enabled || !rows.length || rows.length > 100}
        >
          {busy ? "生成中…" : "生成课程优化建议"}
        </Button>
        <span className="text-xs text-muted-foreground">
          单次最多 100 门课程；建议不覆盖导入源文件。
        </span>
      </div>
      {!enabled && (
        <WorkspaceNotice>
          模型服务尚未配置，建议生成暂不可用。可继续整理课程映射。
        </WorkspaceNotice>
      )}
      {busy && <WorkspacePending />}
      {message && (
        <WorkspaceNotice tone={failed ? "error" : "success"}>
          {message}
        </WorkspaceNotice>
      )}
      {!!suggestions.length && (
        <section>
          <h3>待复核建议</h3>
          {suggestions.map((item) => (
            <div key={item} className="organization-list-row">
              <div>
                <p className="!text-foreground !text-sm">{item}</p>
                {decisions[item] && <Status>{decisions[item]}</Status>}
              </div>
              <div className="flex gap-2 shrink-0">
                <button
                  type="button"
                  className="organization-text-link"
                  onClick={() =>
                    setDecisions({ ...decisions, [item]: "已接受（本机标记）" })
                  }
                >
                  接受
                </button>
                <button
                  type="button"
                  className="organization-text-link"
                  onClick={() =>
                    setDecisions({ ...decisions, [item]: "已忽略（本机标记）" })
                  }
                >
                  忽略
                </button>
              </div>
            </div>
          ))}
        </section>
      )}
    </form>
  );
}
