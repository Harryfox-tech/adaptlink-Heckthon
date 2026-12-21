"use client";

import Link from "next/link";
import {
  createContext,
  useContext,
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import {
  ArrowDownToLine,
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Check,
  CheckCheck,
  ChevronDown,
  CircleAlert,
  ClipboardCheck,
  Database,
  FileCheck2,
  FileText,
  Fingerprint,
  Handshake,
  LoaderCircle,
  MapPin,
  RefreshCw,
  Save,
  ScanLine,
  Settings2,
  Target,
  Trash2,
  UploadCloud,
  Waypoints,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  WorkspaceField,
  WorkspaceNotice,
  WorkspaceLoading,
} from "./workspace-feedback";
import {
  DATASET_LABELS,
  EMPTY_CONSTRAINTS,
  EMPTY_SCOPE,
  PROCESS_STAGES,
  checkAdaptation,
  downloadPreparation,
  loadAdaptation,
  loadDatasetSchemas,
  parseLocalDraft,
  removeAdaptationDataset,
  saveAdaptation,
  templateHref,
  uploadAdaptation,
  type AdaptationState,
  type AnalysisConstraints,
  type AnalysisScope,
  type DatasetKind,
  type DatasetSchema,
  type OrganizationRole,
  type StageId,
} from "@/lib/adaptation";
import "./adaptation-workspace.css";
import { SidePanel, Status } from "./workspace-controls";
import { DecisionWorkbench } from "./decision-workbench";
import { ResearchWorkbench } from "./research-workbench";
import type { ResearchDisplayContext } from "@/lib/research";
const ScopeContext = createContext<{
  scope: AnalysisScope;
  constraints: AnalysisConstraints;
  state: AdaptationState | null;
} | null>(null);
export const useAdaptationScope = () => useContext(ScopeContext);

const formatTime = (value: string) =>
  new Intl.DateTimeFormat("zh-CN", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Shanghai",
  }).format(new Date(value));
const statusLabel = (status?: string) =>
  ({
    needs_scope: "待设置范围",
    needs_data: "待补资料",
    inputs_ready: "输入已就绪",
    action_available: "可进入业务",
  })[status ?? ""] ?? "尚未读取";

export function AdaptationWorkspace({
  role,
  compact = false,
  initialStage = "demand",
  initialTab = "scope",
  children,
}: {
  role: OrganizationRole;
  compact?: boolean;
  initialStage?: StageId;
  initialTab?: "scope" | "research";
  children?: React.ReactNode;
}) {
  const uid = useId();
  const [tab, setTab] = useState<string>(initialTab);
  const [researchContext, setResearchContext] = useState<ResearchDisplayContext | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [pendingTab, setPendingTab] = useState<string | null>(null);
  useEffect(() => {
    const query = new URLSearchParams(window.location.search);
    const value = query.get("tab");
    if (["scope", "mapping", "data", "analysis", "research", "records"].includes(value ?? ""))
      setTab(value!);
  }, []);
  const [state, setState] = useState<AdaptationState | null>(null);
  const [schemas, setSchemas] = useState<DatasetSchema[]>([]);
  const [scope, setScope] = useState<AnalysisScope>({ ...EMPTY_SCOPE });
  const [constraints, setConstraints] = useState<AnalysisConstraints>({
    ...EMPTY_CONSTRAINTS,
  });
  const [stage, setStage] = useState<StageId>(initialStage);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [loadError, setLoadError] = useState("");
  const [notice, setNotice] = useState<{
    text: string;
    tone: "success" | "error" | "info";
  }>({ text: "", tone: "info" });
  const [restorable, setRestorable] =
    useState<ReturnType<typeof parseLocalDraft>>(null);
  const [localStatus, setLocalStatus] = useState("");
  const [kind, setKind] = useState<DatasetKind>("jobs");
  const [sourceName, setSourceName] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [fileKey, setFileKey] = useState(0);
  const [removing, setRemoving] = useState<string | null>(null);
  const scopeRef = useRef<HTMLFormElement>(null);
  const tabsRef = useRef<HTMLDivElement>(null);
  const initialized = useRef(false);
  const baselineRef = useRef<AdaptationState | null>(null);
  const draftRef = useRef({ scope, constraints });
  draftRef.current = { scope, constraints };
  const dirty =
    state !== null &&
    (JSON.stringify(scope) !== JSON.stringify(state.scope) ||
      JSON.stringify(constraints) !== JSON.stringify(state.constraints));
  const localKey = state
    ? `adaptlink:adaptation:${role}:${state.owner_id}`
    : null;
  const active = PROCESS_STAGES.find((item) => item.id === stage)!;
  const activeState = state?.stages.find((item) => item.id === stage);
  const schema = schemas.find((item) => item.kind === kind);
  const currentSources =
    state?.datasets.filter((item) => item.scope_matches) ?? [];
  const readyKinds = new Set(currentSources.map((item) => item.kind));
  const fullHref =
    role === "school" ? "/school/curriculum" : "/enterprise/analytics";

  const reload = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setLoadError("");
      try {
        const [next, nextSchemas] = await Promise.all([
          loadAdaptation(signal),
          compact ? Promise.resolve([]) : loadDatasetSchemas(signal),
        ]);
        if (next.role !== role)
          throw new Error("当前账号身份与工作台不一致，请重新登录。");
        const before = baselineRef.current;
        const editing =
          before !== null &&
          (JSON.stringify(draftRef.current.scope) !==
            JSON.stringify(before.scope) ||
            JSON.stringify(draftRef.current.constraints) !==
              JSON.stringify(before.constraints));
        setState(next);
        setSchemas(nextSchemas);
        baselineRef.current = next;
        if (!editing) {
          setScope(next.scope);
          setConstraints(next.constraints);
        }
        if (!initialized.current) {
          initialized.current = true;
          try {
            setRestorable(
              parseLocalDraft(
                localStorage.getItem(
                  `adaptlink:adaptation:${role}:${next.owner_id}`,
                ),
              ),
            );
          } catch {
            setLocalStatus("本机暂存不可用，可导出准备记录保留输入。");
          }
        }
      } catch (error) {
        if (!signal?.aborted)
          setLoadError(
            error instanceof Error ? error.message : "工作区未能读取，请重试。",
          );
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [compact, role],
  );
  useEffect(() => {
    const controller = new AbortController();
    void reload(controller.signal);
    return () => controller.abort();
  }, [reload]);
  useEffect(() => {
    const refresh = () => {
      void reload();
    };
    window.addEventListener("adaptlink:adaptation-changed", refresh);
    return () =>
      window.removeEventListener("adaptlink:adaptation-changed", refresh);
  }, [reload]);
  useEffect(() => {
    if (compact || !localKey || !dirty) return;
    const timer = setTimeout(() => {
      try {
        localStorage.setItem(
          localKey,
          JSON.stringify({
            ...draftRef.current,
            savedAt: new Date().toISOString(),
          }),
        );
        setLocalStatus("未保存的更改已暂存在本机");
      } catch {
        setLocalStatus("本机暂存失败，请导出准备记录保留输入。");
      }
    }, 350);
    return () => clearTimeout(timer);
  }, [scope, constraints, dirty, localKey, compact]);

  function accept(next: AdaptationState, resetDraft = false) {
    setState(next);
    baselineRef.current = next;
    setRemoving(null);
    if (resetDraft) {
      setScope(next.scope);
      setConstraints(next.constraints);
      setRestorable(null);
      setLocalStatus("");
      if (localKey) {
        try {
          localStorage.removeItem(localKey);
        } catch {
          /* The server result is still valid. */
        }
      }
    }
  }
  async function act(
    key: string,
    work: () => Promise<AdaptationState>,
    message: string,
    resetDraft = false,
  ) {
    if (busy) return;
    setBusy(key);
    setNotice({ text: "", tone: "info" });
    try {
      accept(await work(), resetDraft);
      setNotice({ text: message, tone: "success" });
      return true;
    } catch (error) {
      setNotice({
        text:
          error instanceof Error
            ? error.message
            : "操作未完成，填写内容已保留。",
        tone: "error",
      });
      return false;
    } finally {
      setBusy("");
    }
  }
  function selectStage(id: StageId) {
    setStage(id);
    if (tab === "research") window.dispatchEvent(new CustomEvent("adaptlink:research-stage", { detail: id }));
    const url = new URL(window.location.href);
    url.searchParams.set("stage", id);
    url.searchParams.set("tab", tab);
    window.history.replaceState(null, "", url);
    setNotice({ text: "", tone: "info" });
  }
  function onTabsKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const index = PROCESS_STAGES.findIndex((item) => item.id === stage);
    const next = ["ArrowRight", "ArrowDown"].includes(event.key)
      ? (index + 1) % 5
      : ["ArrowLeft", "ArrowUp"].includes(event.key)
        ? (index + 4) % 5
        : event.key === "Home"
          ? 0
          : event.key === "End"
            ? 4
            : -1;
    if (next < 0) return;
    event.preventDefault();
    selectStage(PROCESS_STAGES[next].id);
    tabsRef.current
      ?.querySelectorAll<HTMLButtonElement>('[role="tab"]')
      [next]?.focus();
  }
  function openData(selected: DatasetKind) {
    setKind(selected);
    changeTab("data");
  }
  function changeTab(next: string) {
    if (dirty) {
      setPendingTab(next);
      return;
    }
    goTab(next);
  }
  function goTab(next: string) {
    setTab(next);
    const url = new URL(window.location.href);
    url.searchParams.set("stage", stage);
    url.searchParams.set("tab", next);
    window.history.replaceState(null, "", url);
  }
  async function save(event: FormEvent) {
    event.preventDefault();
    if (!state) return;
    await act(
      "save",
      () => saveAdaptation(state.revision, scope, constraints),
      "分析范围与约束已保存。后续资料会关联到这个版本。",
      true,
    );
  }
  async function upload(event: FormEvent) {
    event.preventDefault();
    if (!state || !file || dirty) return;
    if (file.size > 10 * 1024 * 1024) {
      setNotice({
        text: "文件超过 10 MB，请按范围拆分后导入。",
        tone: "error",
      });
      return;
    }
    const ok = await act(
      "upload",
      () => uploadAdaptation(state.revision, kind, file, sourceName, sourceUrl),
      "资料字段已验证并保存。准备清单已更新，专业分析仍待执行。",
    );
    if (ok) {
      setFile(null);
      setFileKey((value) => value + 1);
      setImportOpen(false);
    }
  }
  const unavailable = state?.storage_status === "unavailable";

  if (loading && !state) return <WorkspaceLoading compact />;
  if (compact)
    return (
      <section className="adaptation-compact" aria-label="产教适配进度">
        <div className="adaptation-compact-meta">
          <strong>产教适配</strong>
          <span>
            {state?.scope.major
              ? `${state.scope.major} · ${state.scope.curriculum_version || "未设版本"}`
              : "尚未设置分析范围"}
          </span>
          <span>{readyKinds.size}/6 类资料</span>
        </div>
        {loadError ? (
          <WorkspaceNotice tone="error">
            {loadError}
            <button onClick={() => void reload()}>重试</button>
          </WorkspaceNotice>
        ) : (
          <div className="adaptation-compact-flow">
            {PROCESS_STAGES.map((item) => (
              <Link
                key={item.id}
                href={`${fullHref}?stage=${item.id}&tab=${item.id === "demand" ? "scope" : "data"}`}
              >
                <Status
                  tone={
                    state?.stages.find((v) => v.id === item.id)?.status ===
                    "inputs_ready"
                      ? "success"
                      : "neutral"
                  }
                >
                  {item.title}
                </Status>
                <small>
                  {loading
                    ? "读取中"
                    : statusLabel(
                        state?.stages.find((v) => v.id === item.id)?.status,
                      )}
                </small>
              </Link>
            ))}
            <Link className="organization-text-link" href={fullHref}>
              继续准备
              <ArrowRight size={14} />
            </Link>
          </div>
        )}
        {role === "school" && (
          <p className="adaptation-save-note">
            {loading
              ? "正在读取资料清单…"
              : `待补：${
                  (Object.keys(DATASET_LABELS) as DatasetKind[])
                    .filter((k) => !readyKinds.has(k))
                    .map((k) => DATASET_LABELS[k])
                    .join("、") || "资料类型已齐全，待分析"
                }`}
          </p>
        )}
      </section>
    );
  return (
    <ScopeContext.Provider value={{ scope, constraints, state }}>
      <section
        className="adaptation-workspace"
        aria-label="产教适配决策流程"
        aria-busy={loading}
      >
        <aside className="adaptation-task-list">
          <div className="adaptation-scope-summary">
            <strong>{tab === "research" ? researchContext?.major ?? "真实资料研究" : scope.major || "待设置专业"}</strong>
            <p>{tab === "research" ? researchContext?.institution ?? "读取当前账号资料…" : scope.organization || "待设置分析单位"}</p>
            <small>
              {tab === "research" ? researchContext?.version ? `${researchContext.version}级 · ${researchContext.program_type ?? "按原件培养类别"}` : "按当前岗位专项和原件分析" : `${scope.curriculum_version || "未设培养版本"} · v${state?.revision ?? 0}`}
            </small>
          </div>
          <div
            ref={tabsRef}
            role="tablist"
            aria-label="选择分析步骤"
            aria-orientation="vertical"
            onKeyDown={onTabsKeyDown}
          >
            {PROCESS_STAGES.map((item, index) => (
              <button
                key={item.id}
                id={`${uid}-tab-${item.id}`}
                type="button"
                role="tab"
                aria-selected={stage === item.id}
                aria-controls={`${uid}-panel`}
                tabIndex={stage === item.id ? 0 : -1}
                onClick={() => selectStage(item.id)}
              >
                <span>{index + 1}</span>
                <div>
                  <strong>{item.title}</strong>
                  <small>
                    {tab === "research" ? ({ demand: "需求原文与统计", gap: "培养原件与差距", design: researchContext?.run_id ? "候选任务已保存" : "可创建分析任务", verify: researchContext?.status === "running" ? "任务正在运行" : "结论仍需内容复核", action: "审批后落实" })[item.id] : statusLabel(
                      state?.stages.find((v) => v.id === item.id)?.status,
                    )}
                  </small>
                </div>
              </button>
            ))}
          </div>
          <p>{tab === "research" ? researchContext ? researchContext.source_documents === undefined ? "历史任务输入快照" : `${researchContext.source_documents}份原件 · ${researchContext.program_count}份培养方案` : "正在读取研究资料" : `${readyKinds.size}/6 类资料已接入`}</p>
        </aside>
        <div
          className="adaptation-content"
          id={`${uid}-panel`}
          role="tabpanel"
          aria-labelledby={`${uid}-tab-${stage}`}
        >
          <div className="adaptation-stage-heading">
            <div>
              <h2>{tab === "research" ? "专业培养分析" : active.title}</h2>
              <p>{tab === "research" ? "按当前资料和任务范围查看证据、生成候选、检查与修订；手动资料准备状态不作为本任务的分析结论。" : active.purpose}</p>
            </div>
            <Status
              tone={
                activeState?.status === "inputs_ready" ? "success" : "neutral"
              }
            >
              {tab === "research" ? researchContext?.run_id ? "研究任务" : "研究资料" : statusLabel(activeState?.status)}
            </Status>
          </div>
          {tab !== "research" && <div className="adaptation-needed">
            {(activeState?.required_datasets ?? active.kinds).map((k) => (
              <button type="button" key={k} onClick={() => openData(k)}>
                <Status tone={readyKinds.has(k) ? "success" : "neutral"}>
                  {DATASET_LABELS[k]} · {readyKinds.has(k) ? "已接入" : "待补"}
                </Status>
              </button>
            ))}
            {stage === "action" && (
              <Link
                className="organization-primary"
                href={
                  role === "school"
                    ? "/school/analytics"
                    : "/enterprise/jobs?publish=1"
                }
              >
                {role === "school" ? "进入决策复核" : "发布职位"}
              </Link>
            )}
          </div>
          }
          {loadError && (
            <WorkspaceNotice tone="error">
              {loadError}
              <button
                type="button"
                className="organization-text-link"
                onClick={() => void reload()}
              >
                重新读取
              </button>
            </WorkspaceNotice>
          )}
          {state?.storage_message && (
            <div id={`${uid}-storage`}>
              <WorkspaceNotice>{state.storage_message}</WorkspaceNotice>
            </div>
          )}
          {restorable && (
            <WorkspaceNotice>
              发现本机草稿。
              <button
                type="button"
                className="organization-text-link"
                onClick={() => {
                  setScope(restorable.scope);
                  setConstraints(restorable.constraints);
                  setRestorable(null);
                }}
              >
                恢复草稿
              </button>
              <button
                type="button"
                className="organization-text-link"
                onClick={() => {
                  if (localKey) localStorage.removeItem(localKey);
                  setRestorable(null);
                }}
              >
                丢弃草稿
              </button>
            </WorkspaceNotice>
          )}
          {notice.text && notice.tone !== "success" && (
            <WorkspaceNotice tone={notice.tone}>{notice.text}</WorkspaceNotice>
          )}
          {pendingTab && (
            <WorkspaceNotice tone="warning">
              有未保存的范围更改。
              <button
                type="button"
                className="organization-text-link"
                disabled={!!busy || unavailable}
                onClick={async () => {
                  if (
                    state &&
                    (await act(
                      "save",
                      () => saveAdaptation(state.revision, scope, constraints),
                      "已保存",
                      true,
                    ))
                  ) {
                    goTab(pendingTab);
                    setPendingTab(null);
                  }
                }}
              >
                保存后切换
              </button>
              <button
                type="button"
                className="organization-text-link"
                onClick={() => {
                  goTab(pendingTab);
                  setPendingTab(null);
                }}
              >
                保留输入并切换
              </button>
              <button type="button" onClick={() => setPendingTab(null)}>
                取消
              </button>
            </WorkspaceNotice>
          )}
          <div
            className="organization-tabs"
            role="tablist"
            aria-label="工作区内容"
          >
            {[
              ["scope", "范围与约束"],
              ...(role === "school" ? [["mapping", "课程映射"]] : []),
              ["data", "资料清单"],
              ["analysis", "分析与方案"],
              ["research", "专业培养分析"],
              ["records", "执行记录"],
            ].map(([key, label]) => (
              <button
                key={key}
                id={`${uid}-content-${key}`}
                type="button"
                role="tab"
                aria-controls={`${uid}-${key}-panel`}
                aria-selected={tab === key}
                onClick={() => changeTab(key)}
              >
                {label}
              </button>
            ))}
          </div>
          <div
            id={`${uid}-scope-panel`}
            role="tabpanel"
            aria-labelledby={`${uid}-content-scope`}
            hidden={tab !== "scope"}
          >
            <form
              onSubmit={(event) => void save(event)}
              ref={scopeRef}
              className="adaptation-scope-form"
            >
              <div className="adaptation-section-heading">
                <div>
                  <h3>分析范围与约束</h3>
                  <p>保存后，资料将关联到当前范围版本。</p>
                </div>
                <Fingerprint size={27} strokeWidth={1.3} aria-hidden="true" />
              </div>
              <fieldset
                disabled={!!busy || loading || unavailable || !state}
                aria-describedby={unavailable ? `${uid}-storage` : undefined}
                className="min-w-0 space-y-4"
              >
                <div className="organization-form-grid">
                  {(
                    [
                      [
                        "organization",
                        "分析单位",
                        "填写学校、学院或企业名称",
                        true,
                      ],
                      ["major", "目标专业", "填写本次分析的专业", true],
                      ["region", "目标地区", "填写市场需求的地区范围", true],
                      [
                        "industry",
                        "行业或岗位群",
                        "填写关注的产业或岗位群",
                        false,
                      ],
                      ["period", "数据时段", "填写数据覆盖的年份或区间", true],
                      [
                        "curriculum_version",
                        "培养方案版本",
                        "填写年级或方案版本",
                        false,
                      ],
                    ] as const
                  ).map(([key, label, placeholder, required]) => (
                    <WorkspaceField
                      key={key}
                      id={`${uid}-${key}`}
                      label={label}
                      required={required}
                    >
                      <Input
                        id={`${uid}-${key}`}
                        maxLength={
                          key === "period"
                            ? 80
                            : key === "region" || key === "curriculum_version"
                              ? 120
                              : 160
                        }
                        aria-required={required}
                        placeholder={placeholder}
                        value={scope[key]}
                        onChange={(event) =>
                          setScope((value) => ({
                            ...value,
                            [key]: event.target.value,
                          }))
                        }
                      />
                    </WorkspaceField>
                  ))}
                </div>
                <WorkspaceField
                  id={`${uid}-objective`}
                  label="本次分析目标"
                  required
                  hint="* 为正式分析所需，草稿可先保存已知内容。"
                >
                  <Textarea
                    id={`${uid}-objective`}
                    aria-required="true"
                    maxLength={2000}
                    rows={2}
                    placeholder="如：核对课程与目标岗位要求，明确实践训练重点。"
                    value={scope.objective}
                    onChange={(event) =>
                      setScope((value) => ({
                        ...value,
                        objective: event.target.value,
                      }))
                    }
                  />
                </WorkspaceField>
                <details
                  className="adaptation-constraints"
                  open={
                    Object.values(constraints).some(
                      (v) => v !== null && v !== "",
                    ) || undefined
                  }
                >
                  <summary>
                    <Settings2 size={16} aria-hidden="true" />
                    设置现实约束<span>可选，支持后续复核</span>
                    <ChevronDown size={16} aria-hidden="true" />
                  </summary>
                  <div className="adaptation-constraint-fields">
                    <div className="organization-form-grid">
                      <WorkspaceField
                        id={`${uid}-credits`}
                        label="课程学分合计上限"
                      >
                        <Input
                          id={`${uid}-credits`}
                          type="number"
                          step="0.5"
                          min="0.5"
                          max="500"
                          value={constraints.credit_limit ?? ""}
                          onChange={(event) =>
                            setConstraints((value) => ({
                              ...value,
                              credit_limit:
                                event.target.value === ""
                                  ? null
                                  : Number(event.target.value),
                            }))
                          }
                        />
                      </WorkspaceField>
                      <WorkspaceField
                        id={`${uid}-enrollment`}
                        label="年度招生调整上限（%）"
                      >
                        <Input
                          id={`${uid}-enrollment`}
                          type="number"
                          step="0.1"
                          min="0"
                          max="100"
                          value={constraints.enrollment_change_limit ?? ""}
                          onChange={(event) =>
                            setConstraints((value) => ({
                              ...value,
                              enrollment_change_limit:
                                event.target.value === ""
                                  ? null
                                  : Number(event.target.value),
                            }))
                          }
                        />
                      </WorkspaceField>
                    </div>
                    {(
                      [
                        ["faculty", "师资与教学安排"],
                        ["prerequisites", "必修与先修关系"],
                        ["resources", "实验及资源边界"],
                        ["direction_rules", "方向分流规则"],
                      ] as const
                    ).map(([key, label]) => (
                      <WorkspaceField
                        key={key}
                        id={`${uid}-${key}`}
                        label={label}
                      >
                        <Textarea
                          id={`${uid}-${key}`}
                          rows={2}
                          maxLength={2000}
                          value={constraints[key]}
                          onChange={(event) =>
                            setConstraints((value) => ({
                              ...value,
                              [key]: event.target.value,
                            }))
                          }
                        />
                      </WorkspaceField>
                    ))}
                    <p>当前检查学分边界；文字约束会保留，尚未自动求解。</p>
                  </div>
                </details>
                <div className="adaptation-form-actions">
                  <Button
                    type="submit"
                    disabled={!state || unavailable || !dirty}
                  >
                    {busy === "save" ? (
                      <LoaderCircle
                        size={16}
                        className="adaptation-spin"
                        aria-hidden="true"
                      />
                    ) : (
                      <Save size={16} aria-hidden="true" />
                    )}
                    保存范围与约束
                  </Button>
                  <button
                    type="button"
                    disabled={!dirty}
                    className="adaptation-text-button"
                    onClick={() => {
                      if (state) {
                        setScope(state.scope);
                        setConstraints(state.constraints);
                      }
                    }}
                  >
                    撤销未保存更改
                  </button>
                </div>
              </fieldset>
              <p className="adaptation-save-note" aria-live="polite">
                {(notice.tone === "success" && notice.text) || localStatus ||
                  (state?.updated_at
                    ? `上次云端保存：${formatTime(state.updated_at)}`
                    : "尚未保存到云端。准备记录不会生成匹配分数。")}
              </p>
            </form>
          </div>
          {role === "school" && (
            <div
              id={`${uid}-mapping-panel`}
              role="tabpanel"
              aria-labelledby={`${uid}-content-mapping`}
              hidden={tab !== "mapping"}
            >
              {children}
            </div>
          )}
          <div
            id={`${uid}-data-panel`}
            role="tabpanel"
            aria-labelledby={`${uid}-content-data`}
            hidden={tab !== "data"}
          >
            <div className="adaptation-data-tools">
              <p>CSV / JSON · 单份不超过 10 MB</p>
              <Button
                variant="outline"
                disabled={!state || !!busy || dirty || unavailable}
                onClick={() =>
                  state &&
                  void act(
                    "check",
                    () => checkAdaptation(state.revision),
                    "准备检查已更新",
                  )
                }
              >
                检查准备情况
              </Button>
            </div>
            <div data-ui="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>资料类型</th>
                    <th>本步骤</th>
                    <th>状态 / 条数</th>
                    <th>最近导入</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {(Object.keys(DATASET_LABELS) as DatasetKind[]).map((k) => {
                    const sources = currentSources.filter((d) => d.kind === k);
                    const last = sources.at(-1);
                    return (
                      <tr key={k}>
                        <td>{DATASET_LABELS[k]}</td>
                        <td>
                          {(
                            activeState?.required_datasets ?? active.kinds
                          ).includes(k)
                            ? "必需"
                            : "—"}
                        </td>
                        <td>
                          <Status tone={sources.length ? "success" : "neutral"}>
                            {sources.length
                              ? `${sources.reduce((a, d) => a + d.row_count, 0)} 条`
                              : state?.datasets.some((d) => d.kind === k)
                                ? "范围变化，待复核"
                                : "待补资料"}
                          </Status>
                        </td>
                        <td>{last ? formatTime(last.imported_at) : "—"}</td>
                        <td>
                          <div className="adaptation-row-actions">
                            <a
                              href={templateHref(k)}
                              download
                              className="organization-text-link"
                            >
                              模板
                            </a>
                            <button
                              className="organization-text-link"
                              disabled={
                                dirty ||
                                unavailable ||
                                loading ||
                                !!busy ||
                                !state
                              }
                              onClick={() => {
                                setKind(k);
                                setImportOpen(true);
                              }}
                            >
                              导入
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {!!state?.datasets.length && (
              <details className="adaptation-source-details">
                <summary>来源记录与移除（{state.datasets.length}）</summary>
                {state.datasets.map((d) => (
                  <div key={d.id} className="organization-list-row">
                    <div>
                      <strong>{d.filename}</strong>
                      <p>
                        {d.source_name} · {d.row_count} 条 ·{" "}
                        {d.scope_matches ? "当前范围" : "原范围，待核对"}
                      </p>
                    </div>
                    {removing === d.id ? (
                      <div>
                        <button
                          type="button"
                          className="organization-text-link"
                          disabled={!!busy}
                          onClick={() =>
                            void act(
                              "remove",
                              () =>
                                removeAdaptationDataset(state.revision, d.id),
                              "资料已移除",
                            )
                          }
                        >
                          确认移除
                        </button>
                        <button type="button" onClick={() => setRemoving(null)}>
                          取消
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        className="organization-text-link"
                        disabled={dirty || !!busy}
                        onClick={() => setRemoving(d.id)}
                      >
                        移除
                      </button>
                    )}
                  </div>
                ))}
              </details>
            )}
          </div>
          <div id={`${uid}-analysis-panel`} role="tabpanel" aria-labelledby={`${uid}-content-analysis`} hidden={tab !== "analysis"}>
            {tab === "analysis" && <DecisionWorkbench disabled={dirty} href={role === "school" ? "/school/curriculum?tab=analysis" : "/enterprise/analytics?tab=analysis"} />}
          </div>
          <div id={`${uid}-research-panel`} role="tabpanel" aria-labelledby={`${uid}-content-research`} hidden={tab !== "research"}>
            {tab === "research" && <ResearchWorkbench onContextChange={setResearchContext} />}
          </div>
          <div
            id={`${uid}-records-panel`}
            role="tabpanel"
            aria-labelledby={`${uid}-content-records`}
            hidden={tab !== "records"}
          >
            <div className="adaptation-data-tools">
              <h3>准备检查与执行记录</h3>
              <Button
                variant="outline"
                onClick={() =>
                  downloadPreparation(state, scope, constraints, dirty)
                }
              >
                导出准备记录
              </Button>
            </div>
            {dirty && (
              <p className="adaptation-save-note">
                当前输入尚未保存。以下检查仍对应上次保存范围；导出草稿时会明确标注。
              </p>
            )}
            {state?.checked_at && (
              <div className="adaptation-check-results">
                {state.checks.map((item) => (
                  <div key={item.key} data-status={item.status}>
                    {item.status === "ready" ? (
                      <Check size={16} aria-hidden="true" />
                    ) : (
                      <CircleAlert size={16} aria-hidden="true" />
                    )}
                    <div>
                      <strong>{item.label}</strong>
                      <p>{item.detail}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
            <ol className="adaptation-timeline">
              {state?.events.length ? (
                [...state.events]
                  .reverse()
                  .slice(0, 6)
                  .map((item) => (
                    <li key={item.id}>
                      <span className="adaptation-timeline-dot" />
                      <div>
                        <strong>{item.action}</strong>
                        <p>{item.detail}</p>
                      </div>
                      <time dateTime={item.created_at}>
                        {formatTime(item.created_at)}
                      </time>
                    </li>
                  ))
              ) : (
                <li className="adaptation-timeline-empty">
                  <BookOpen size={20} aria-hidden="true" />
                  <p>
                    还没有执行记录。先保存分析范围，建立第一份真实准备记录。
                  </p>
                </li>
              )}
            </ol>
          </div>
        </div>
        <SidePanel
          open={importOpen}
          title={`导入${DATASET_LABELS[kind]}`}
          onClose={() => setImportOpen(false)}
          busy={!!busy}
        >
          <div className="adaptation-import-layout">
            <div className="adaptation-schema">
              <label htmlFor={`${uid}-kind`}>资料类型</label>
              <select
                id={`${uid}-kind`}
                value={kind}
                onChange={(event) => setKind(event.target.value as DatasetKind)}
              >
                {(Object.keys(DATASET_LABELS) as DatasetKind[]).map((item) => (
                  <option key={item} value={item}>
                    {DATASET_LABELS[item]}
                  </option>
                ))}
              </select>
              <p>{schema?.description ?? "选择资料类型后查看必填字段。"}</p>
              {schema && (
                <dl>
                  <dt>必填字段</dt>
                  <dd>
                    {schema.required_fields.map((key) => (
                      <span key={key}>
                        {schema.field_labels[key]}
                        <code>{key}</code>
                      </span>
                    ))}
                  </dd>
                </dl>
              )}
              <a
                href={templateHref(kind)}
                download={`adaptlink-${kind}-template.csv`}
                className="organization-text-link"
              >
                <ArrowDownToLine size={15} aria-hidden="true" />
                下载空白模板
              </a>
            </div>
            <form
              onSubmit={(event) => void upload(event)}
              className="adaptation-upload-form"
            >
              <fieldset
                disabled={!!busy || loading || !state || unavailable || dirty}
                className="min-w-0 space-y-4"
              >
                <div className="organization-form-grid">
                  <WorkspaceField
                    id={`${uid}-source`}
                    label="资料来源"
                    required
                  >
                    <Input
                      id={`${uid}-source`}
                      required
                      maxLength={200}
                      placeholder="填写发布单位、文件名称或来源说明"
                      value={sourceName}
                      onChange={(event) => setSourceName(event.target.value)}
                    />
                  </WorkspaceField>
                  <WorkspaceField id={`${uid}-url`} label="来源链接（可选）">
                    <Input
                      id={`${uid}-url`}
                      type="url"
                      maxLength={2000}
                      placeholder="https://"
                      value={sourceUrl}
                      onChange={(event) => setSourceUrl(event.target.value)}
                    />
                  </WorkspaceField>
                </div>
                <label
                  className="adaptation-file-picker"
                  htmlFor={`${uid}-file`}
                >
                  <UploadCloud size={24} strokeWidth={1.5} aria-hidden="true" />
                  <span>
                    <strong>{file ? file.name : "选择一份真实资料"}</strong>
                    <small>
                      {file
                        ? `${(file.size / 1024).toFixed(1)} KB · 导入前会检查字段和格式`
                        : "CSV 或 JSON · 空模板不会计入已接入资料"}
                    </small>
                  </span>
                  <span className="adaptation-file-action">选择文件</span>
                  <input
                    key={fileKey}
                    id={`${uid}-file`}
                    type="file"
                    required
                    accept=".csv,.json"
                    onChange={(event) =>
                      setFile(event.target.files?.[0] ?? null)
                    }
                  />
                </label>
                <Button type="submit" disabled={!file || !sourceName.trim()}>
                  {busy === "upload" ? (
                    <LoaderCircle
                      size={16}
                      className="adaptation-spin"
                      aria-hidden="true"
                    />
                  ) : (
                    <Database size={16} aria-hidden="true" />
                  )}
                  验证并导入
                </Button>
              </fieldset>
              <p className="adaptation-save-note">
                {dirty
                  ? "保存新的分析范围后，再导入属于该范围的资料。"
                  : unavailable
                    ? "存储暂不可用，模板仍可下载。"
                    : "来源链接仅用于登记，不会自动抓取。导入后保留文件摘要与版本记录。"}
              </p>
            </form>
          </div>
        </SidePanel>
      </section>
    </ScopeContext.Provider>
  );
}
