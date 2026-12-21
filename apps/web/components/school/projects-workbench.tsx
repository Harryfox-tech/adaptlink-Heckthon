"use client";
import { useEffect, useState, type FormEvent } from "react";
import {
  SidePanel,
  Status,
  useDebounced,
} from "@/components/organization/workspace-controls";
import { RefreshCw, Plus } from "lucide-react";
import {
  generateSchoolProjectQuestions,
  getSchoolProjectsData,
  publishSchoolProject,
} from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  WorkspaceEmpty,
  WorkspaceField,
  WorkspaceNotice,
  WorkspacePending,
} from "@/components/organization/workspace-feedback";

type ProjectItem = {
  project_id: string;
  name: string;
  need: string;
  slots: number;
  status: string;
  created_at: string;
};
export function SchoolProjectsWorkbench({
  initialProjects,
  initialReadFailed = false,
}: {
  initialProjects: ProjectItem[];
  initialReadFailed?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [keyword, setKeyword] = useState("");
  const query = useDebounced(keyword);
  useEffect(() => {
    setOpen(new URLSearchParams(location.search).get("publish") === "1");
  }, []);
  const [name, setName] = useState("");
  const [need, setNeed] = useState("");
  const [slots, setSlots] = useState("1");
  const [projects, setProjects] = useState(initialProjects);
  const [readFailed, setReadFailed] = useState(initialReadFailed);
  const [questions, setQuestions] = useState<string[]>([]);
  const [busy, setBusy] = useState<"publish" | "questions" | "refresh" | null>(
    null,
  );
  const [notice, setNotice] = useState("");
  const [tone, setTone] = useState<"success" | "error" | "warning">("success");
  const [publishedInput, setPublishedInput] = useState("");
  const signature = JSON.stringify([name.trim(), need.trim(), slots]);
  const alreadyPublished = publishedInput === signature;
  async function refresh() {
    if (busy) return;
    setBusy("refresh");
    setNotice("");
    try {
      setProjects((await getSchoolProjectsData()).projects);
      setReadFailed(false);
    } catch {
      setReadFailed(true);
      setTone("error");
      setNotice("项目列表加载失败，请重试刷新。");
    } finally {
      setBusy(null);
    }
  }
  async function run(action: "publish" | "questions") {
    if (busy || (action === "publish" && alreadyPublished)) return;
    setNotice("");
    const count = Number(slots);
    if (
      !name.trim() ||
      !need.trim() ||
      (action === "publish" &&
        (!Number.isInteger(count) || count < 1 || count > 100))
    ) {
      setTone("error");
      setNotice("请填写项目名称、实践方向和 1–100 的整数名额。");
      return;
    }
    setBusy(action);
    try {
      if (action === "questions") {
        const result = await generateSchoolProjectQuestions({
          name: name.trim(),
          need: need.trim(),
        });
        setQuestions(result.questions);
        setTone("success");
        setNotice("面试问题已生成，请结合实际项目核对。");
        return;
      }
      const result = await publishSchoolProject({
        name: name.trim(),
        need: need.trim(),
        slots: count,
      });
      if (!result.saved) throw new Error("项目未保存");
      setPublishedInput(signature);
      try {
        const refreshed = await getSchoolProjectsData();
        setProjects(refreshed.projects);
        setReadFailed(false);
        if (
          !refreshed.projects.some(
            (item) => item.project_id === result.project_id,
          )
        )
          throw new Error("待核验");
        setTone("success");
        setNotice("项目已发布，并在项目列表中核验。");
        setOpen(false);
      } catch {
        setTone("warning");
        setNotice(
          "项目已提交，列表暂未核验。请刷新项目列表查看，避免重复发布。",
        );
      }
    } catch {
      setTone("error");
      setNotice("操作未完成，请检查网络与登录状态后重试。填写内容已保留。");
    } finally {
      setBusy(null);
    }
  }
  function submit(event: FormEvent) {
    event.preventDefault();
    void run("publish");
  }
  return (
    <div className="space-y-4">
      <section className="organization-section">
        <div className="organization-section-head">
          <div>
            <h2>项目招募目录</h2>
            <p>
              {readFailed
                ? "列表尚未读取"
                : `当前公开项目 ${projects.length} 个`}
            </p>
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline"
              disabled={!!busy}
              aria-label="刷新项目列表"
              onClick={() => void refresh()}
            >
              <RefreshCw size={14} />
            </Button>
            <Button onClick={() => setOpen(true)}>
              <Plus size={14} />
              发布实践项目
            </Button>
          </div>
        </div>
        <div className="organization-list-toolbar">
          <Input
            aria-label="搜索项目"
            placeholder="搜索项目名称或方向"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
          />
        </div>
        {readFailed ? (
          <WorkspaceNotice tone="error">
            项目列表读取失败。
            <button
              className="organization-text-link"
              onClick={() => void refresh()}
            >
              重新读取
            </button>
          </WorkspaceNotice>
        ) : !projects.length ? (
          <WorkspaceEmpty
            title="还没有公开招募项目"
            description="发布实践机会，说明工作内容与招募名额。"
          >
            <button
              className="organization-primary"
              onClick={() => setOpen(true)}
            >
              发布实践项目
            </button>
          </WorkspaceEmpty>
        ) : !projects.some((p) => (p.name + p.need).includes(query)) ? (
          <WorkspaceEmpty
            title="没有符合条件的项目"
            description="调整搜索关键词。"
          >
            <button
              className="organization-secondary"
              onClick={() => setKeyword("")}
            >
              清除筛选
            </button>
          </WorkspaceEmpty>
        ) : (
          <div data-ui="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>项目名称与方向</th>
                  <th>名额</th>
                  <th>状态</th>
                  <th>发布日期</th>
                </tr>
              </thead>
              <tbody>
                {projects
                  .filter((p) => (p.name + p.need).includes(query))
                  .map((p) => (
                    <tr key={p.project_id}>
                      <td>
                        <details>
                          <summary className="cursor-pointer font-medium">
                            {p.name}
                          </summary>
                          <p className="text-sm text-muted-foreground mt-2 whitespace-pre-wrap">
                            {p.need}
                          </p>
                        </details>
                        <p className="text-xs text-muted-foreground line-clamp-1 mt-1">
                          {p.need}
                        </p>
                      </td>
                      <td>{p.slots}</td>
                      <td>
                        <Status tone="info">{p.status}</Status>
                      </td>
                      <td>{p.created_at?.slice(0, 10) || "—"}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {notice && !open && (
        <WorkspaceNotice tone={tone}>{notice}</WorkspaceNotice>
      )}
      <SidePanel
        open={open}
        title="发布实践项目"
        onClose={() => setOpen(false)}
        busy={!!busy}
      >
        <form onSubmit={submit} className="space-y-5">
          <div className="organization-section-head">
            <div>
              <h2>发布实践项目</h2>
              <p>名称、实践方向与名额将展示在项目招募目录中。</p>
            </div>
          </div>
          <fieldset disabled={!!busy} className="min-w-0 space-y-5">
            <WorkspaceField id="project-name" label="项目名称" required>
              <Input
                id="project-name"
                name="name"
                required
                maxLength={120}
                placeholder="如：校园活动数据分析实践"
                value={name}
                onChange={(event) => {
                  setName(event.target.value);
                  setQuestions([]);
                  setNotice("");
                }}
              />
            </WorkspaceField>
            <WorkspaceField
              id="project-need"
              label="研究或实践方向"
              required
              hint="说明学生将参与的工作与需要的能力。"
            >
              <Textarea
                id="project-need"
                name="need"
                required
                rows={6}
                aria-describedby="project-need-hint"
                placeholder="如：整理活动数据，分析参与变化，并完成可复核的结果报告。"
                value={need}
                onChange={(event) => {
                  setNeed(event.target.value);
                  setQuestions([]);
                  setNotice("");
                }}
              />
            </WorkspaceField>
            <div className="max-w-xs">
              <WorkspaceField id="project-slots" label="招募名额" required>
                <Input
                  id="project-slots"
                  name="slots"
                  type="number"
                  min={1}
                  max={100}
                  step={1}
                  required
                  value={slots}
                  onChange={(event) => setSlots(event.target.value)}
                />
              </WorkspaceField>
            </div>
            <div className="organization-form-actions">
              <Button
                type="button"
                variant="outline"
                onClick={() => setOpen(false)}
              >
                取消
              </Button>
              <Button type="submit" disabled={!!busy || alreadyPublished}>
                {busy === "publish"
                  ? "发布并核验中…"
                  : alreadyPublished
                    ? "该项目已提交"
                    : "发布项目"}
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={!!busy || !name.trim() || !need.trim()}
                onClick={() => void run("questions")}
              >
                {busy === "questions" ? "生成中…" : "准备面试问题"}
              </Button>
            </div>
          </fieldset>
          {busy && (
            <WorkspacePending>
              {busy === "publish"
                ? "正在发布项目并核对列表…"
                : busy === "questions"
                  ? "正在准备项目面试问题…"
                  : "正在读取项目列表…"}
            </WorkspacePending>
          )}
          {notice && (
            <div className="mt-4">
              <WorkspaceNotice tone={tone}>{notice}</WorkspaceNotice>
            </div>
          )}
          {questions.length > 0 && (
            <section className="mt-6 border-t border-border pt-5">
              <h3 className="font-semibold">
                面试问题草案（仅本次编辑，不随项目发布）
              </h3>
              <ol className="mt-3 list-decimal space-y-3 pl-5 text-sm leading-7 text-muted-foreground">
                {questions.map((question, index) => (
                  <li key={index}>
                    <Textarea
                      aria-label={`问题 ${index + 1}`}
                      value={question}
                      onChange={(e) =>
                        setQuestions(
                          questions.map((q, i) =>
                            i === index ? e.target.value : q,
                          ),
                        )
                      }
                    />
                  </li>
                ))}
              </ol>
            </section>
          )}
        </form>
      </SidePanel>
    </div>
  );
}
