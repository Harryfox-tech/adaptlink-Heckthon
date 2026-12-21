"use client";

import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import type { Message, UIMessage } from "ai";
import { createPortal } from "react-dom";
import { useChat } from "ai/react";
import { usePathname, useRouter } from "next/navigation";
import { ArrowUp, Minimize2, Pause, Play, Plus, Square } from "lucide-react";
import type { PlatformRole } from "@/lib/types";
import { readBrowserAccount } from "@/lib/browser-account";
import { PixelLinkMascot, type MascotMood } from "./pixel-link-mascot";
import styles from "./floating-agent.module.css";

const prompts: Record<PlatformRole, string[]> = {
  student: ["帮我找适合的岗位", "执行下一步训练建议", "帮我投递一个岗位"],
  enterprise: [
    "检查产教分析还缺哪些资料",
    "查看已经发布的岗位",
    "帮我创建一个岗位",
  ],
  school: ["检查专业分析还缺哪些资料", "查看项目招募情况", "帮我发布一个项目"],
};

const greetings: Record<PlatformRole, string> = {
  student:
    "告诉我你想完成什么。我能打开建议训练，也能核验并投递平台在招岗位；需要简历或你亲自作答时，我会在这里等你。",
  enterprise:
    "可以让我准备需求分析范围、检查还缺哪些资料，也能查询或创建本企业岗位。需要文件时，我会打开工作台等你上传。",
  school:
    "可以让我整理专业分析范围、检查资料准备情况，也能查询或发布项目。需要真实课程与就业资料时，我会打开工作台等你上传。",
};

type AgentAction = {
  ok?: boolean;
  action?: string;
  href?: string;
  message?: string;
  error?: string;
  goal?: string;
  steps?: string[];
  jobId?: string;
  jobTitle?: string;
};
type TaskState = {
  task_id: string;
  goal: string;
  phase: string;
  revision: number;
  plan: { title: string; status: string; detail?: string }[];
  actions: {
    action_key: string;
    tool_name: string;
    status: string;
    updated_at: string;
    revision: number;
  }[];
  messages: UIMessage[];
};

function taskHistory(task: TaskState | null): UIMessage[] {
  return Array.isArray(task?.messages)
    ? task.messages.filter(message => message &&
      (message.role === "user" || message.role === "assistant") &&
      typeof message.content === "string").slice(-30)
    : [];
}

function messageSnapshot(messages: Message[]) {
  return JSON.stringify({ messages: messages.slice(-30).map(({ parts, ...message }) => message) });
}

async function createTask(accountId: string, replace: boolean): Promise<TaskState> {
  const response = await fetch("/api/v1/platform-agent/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-AdaptLink-Account": accountId },
    body: JSON.stringify({ replace }),
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) throw new Error("服务端任务创建失败");
  return (await response.json()).task;
}
const phaseLabels: Record<string, string> = {
  idle: "等待目标",
  ready: "准备继续",
  running: "执行中",
  waiting: "等待本人操作",
  needs_review: "等待核对",
  done: "本轮完成",
  paused: "已暂停",
};
const stepLabels: Record<string, string> = {
  pending: "待执行",
  started: "进行中",
  completed: "已完成",
  waiting: "等待你",
  failed: "未完成",
  needs_review: "待核对",
};
const toolLabels: Record<string, string> = {
  readAdaptation: "读取分析准备",
  saveAdaptationScope: "保存分析范围",
  checkAdaptationReadiness: "检查资料准备",
  planTask: "执行计划",
  findJobs: "已查询岗位推荐",
  readTraining: "已读取训练摘要",
  readGrowthNotes: "已读取授权成长记录",
  continueTraining: "已打开建议训练",
  startTraining: "已创建训练",
  applyForJob: "投递处理",
  listJobs: "已查询企业岗位",
  createJob: "已创建岗位",
  listProjects: "已查询项目",
  publishProject: "已发布项目",
  navigate: "已打开页面",
};

export function FloatingAgent({
  role,
  dockId,
  initialAccountId,
  desktopStyle = false,
}: {
  role: PlatformRole;
  dockId?: string;
  initialAccountId?: string;
  desktopStyle?: boolean;
}) {
  const [dock, setDock] = useState<HTMLElement | null>(null);
  useEffect(() => {
    if (!dockId) return;
    const query = window.matchMedia("(min-width: 1024px)");
    const update = () =>
      setDock(query.matches ? document.getElementById(dockId) : null);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, [dockId]);
  const pathname = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(!!initialAccountId);
  const [accountId, setAccountId] = useState(initialAccountId ?? "");
  const [taskId, setTaskId] = useState("");
  const [taskState, setTaskState] = useState<TaskState | null>(null);
  const [taskError, setTaskError] = useState("");
  const [taskChanging, setTaskChanging] = useState(false);
  const [editingGoal, setEditingGoal] = useState(false);
  const [goalDraft, setGoalDraft] = useState("");
  const [restored, setRestored] = useState(false);
  const [open, setOpen] = useState(false);
  const [pendingMessage, setPendingMessage] = useState<Message | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [uploadedJobId, setUploadedJobId] = useState("");
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const conversationRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const seenActions = useRef(new Set<string>());
  const resumedSessions = useRef(new Set<string>());
  const saveChain = useRef(Promise.resolve());
  const savingMessage = useRef(false);
  const taskStorageUnavailable = useRef(false);
  const lastSaved = useRef<{ taskId: string; body: string } | null>(null);
  const {
    messages,
    input,
    handleInputChange,
    status,
    error,
    setInput,
    setMessages,
    append,
    stop,
  } = useChat({
    api: "/api/agent",
    headers: accountId ? { "X-AdaptLink-Account": accountId } : undefined,
    body: { pathname, taskId },
  });

  const persistMessages = useCallback((id: string, body: string) => {
    const save = saveChain.current.then(async () => {
      if (lastSaved.current?.taskId === id && lastSaved.current.body === body) return;
      const response = await fetch(`/api/v1/platform-agent/tasks/${encodeURIComponent(id)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", "X-AdaptLink-Account": accountId },
        body,
        keepalive: new TextEncoder().encode(body).length < 60_000,
        signal: AbortSignal.timeout(12000),
      });
      if (!response.ok) throw new Error("save failed");
      lastSaved.current = { taskId: id, body };
    });
    saveChain.current = save.catch(() => {});
    return save;
  }, [accountId]);

  useEffect(() => {
    if (initialAccountId) return;
    let active = true;
    readBrowserAccount()
      .then((user) => {
        if (active) {
          setReady(user?.role === role);
          setAccountId(user?.role === role ? user.id : "");
        }
      })
      .catch(() => {
        if (active) {
          setReady(false);
          setAccountId("");
        }
      });
    return () => {
      active = false;
    };
  }, [role, initialAccountId]);

  useEffect(() => {
    if (!accountId) return;
    let active = true;
    async function restore() {
      let restoredMessages: typeof messages = [];
      try {
        const response = await fetch("/api/v1/platform-agent/tasks/current", {
          cache: "no-store",
          headers: { "X-AdaptLink-Account": accountId },
          signal: AbortSignal.timeout(12000),
        });
        if (response.status === 409) {
          if (active) {
            setMessages([]);
            setTaskId("");
            setTaskState(null);
            setReady(false);
          }
          return;
        }
        if (!response.ok) throw new Error("服务端任务读取失败");
        const { task } = (await response.json()) as { task: TaskState | null };
        restoredMessages = taskHistory(task);
        if (active) {
          taskStorageUnavailable.current = false;
          if (task) lastSaved.current = { taskId: task.task_id, body: messageSnapshot(restoredMessages) };
          setTaskId(task?.task_id ?? "");
          setTaskState(task);
        }
      } catch {
        try {
          const stored = JSON.parse(
            sessionStorage.getItem(`adaptlink-agent:${role}:${accountId}`) ??
              "[]",
          );
          if (Array.isArray(stored))
            restoredMessages = stored
              .filter(
                (message) =>
                  message &&
                  ["user", "assistant"].includes(message.role) &&
                  typeof message.content === "string",
              )
              .slice(-30);
        } catch {
          sessionStorage.removeItem(`adaptlink-agent:${role}:${accountId}`);
        }
        if (active) {
          taskStorageUnavailable.current = true;
          setTaskError("服务端任务暂不可用；本标签页会暂存对话。");
        }
      }
      if (!active) return;
      for (const message of restoredMessages)
        for (const invocation of message.toolInvocations ?? [])
          seenActions.current.add(invocation.toolCallId);
      setMessages(restoredMessages);
      setRestored(true);
    }
    void restore();
    return () => {
      active = false;
    };
  }, [accountId, role, setMessages]);

  useEffect(() => {
    if (restored && accountId)
      sessionStorage.setItem(
        `adaptlink-agent:${role}:${accountId}`,
        JSON.stringify(messages.slice(-30)),
      );
  }, [messages, restored, accountId, role]);

  useEffect(() => {
    if (!restored || !taskId || status !== "ready" || !messages.length || pendingMessage) return;
    const body = messageSnapshot(messages);
    if (lastSaved.current?.taskId === taskId && lastSaved.current.body === body) return;
    let active = true;
    void persistMessages(taskId, body).then(() => {
      if (active) setTaskError("");
    }).catch(() => {
      if (active) setTaskError("服务端任务暂时无法保存；本标签页仍保留对话。");
    });
    void fetch(`/api/v1/platform-agent/tasks/${encodeURIComponent(taskId)}`, {
      cache: "no-store",
      headers: { "X-AdaptLink-Account": accountId },
      signal: AbortSignal.timeout(12000),
    })
      .then((response) => (response.ok ? response.json() : null))
      .then((data) => {
        if (active && data?.task) setTaskState(data.task);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [messages, restored, status, taskId, accountId, pendingMessage, persistMessages]);

  useEffect(() => {
    if (
      !restored ||
      !taskId ||
      status !== "ready" ||
      taskState?.phase === "paused"
    )
      return;
    const review = taskState?.actions.find(
      (action) =>
        action.revision === taskState.revision &&
        (action.status === "needs_review" || action.status === "started"),
    );
    if (!review) return;
    const key = `adaptlink-agent-recheck:${taskId}:${taskState?.revision}:${review.action_key}`;
    if (sessionStorage.getItem(key)) return;
    const delay =
      review.status === "started"
        ? Math.max(0, 120_000 - (Date.now() - Date.parse(review.updated_at)))
        : 0;
    const timer = window.setTimeout(() => {
      if (savingMessage.current || sessionStorage.getItem(key)) return;
      sessionStorage.setItem(key, "1");
      void append({
        role: "user",
        content:
          "上次任务有未核对的操作。请先读取平台真实状态，确认是否已经完成，再继续原目标；不要重复创建或提交。",
      });
    }, delay);
    return () => window.clearTimeout(timer);
  }, [append, restored, status, taskId, taskState, pendingMessage]);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  useEffect(() => {
    if (open && conversationRef.current)
      conversationRef.current.scrollTop = conversationRef.current.scrollHeight;
  }, [messages, open, pendingMessage, uploadError]);

  useEffect(() => {
    if (!restored) return;
    for (const message of messages) {
      for (const invocation of message.toolInvocations ?? []) {
        if (
          invocation.state !== "result" ||
          seenActions.current.has(invocation.toolCallId)
        )
          continue;
        seenActions.current.add(invocation.toolCallId);
        const result = invocation.result as AgentAction;
        if (result?.ok && result.action === "adaptation_saved")
          window.dispatchEvent(new Event("adaptlink:adaptation-changed"));
        if (
          result?.ok &&
          typeof result.href === "string" &&
          result.href.startsWith(`/${role}/`) &&
          ["navigate", "wait_for_student_answer", "adaptation_saved"].includes(
            result.action ?? "",
          )
        ) {
          router.push(result.href);
        }
      }
    }
  }, [messages, role, router, restored]);

  useEffect(() => {
    if (role !== "student" || !restored || status !== "ready") return;
    const waiting = [...messages]
      .reverse()
      .flatMap((message) => message.toolInvocations ?? [])
      .find(
        (invocation) =>
          invocation.state === "result" &&
          (invocation.result as AgentAction)?.action ===
            "wait_for_student_answer",
      );
    if (!waiting || waiting.state !== "result") return;
    const href = (waiting.result as AgentAction).href ?? "";
    const sessionId = new URL(href, window.location.origin).searchParams.get(
      "session",
    );
    if (!sessionId || resumedSessions.current.has(sessionId)) return;
    const resumeKey = `adaptlink-agent-resumed:${accountId}:${sessionId}`;
    if (sessionStorage.getItem(resumeKey)) return;
    let active = true;
    async function check() {
      try {
        const response = await fetch(
          `/api/v1/simulator-v2/sessions/${encodeURIComponent(sessionId!)}`,
          { cache: "no-store" },
        );
        if (!response.ok) return;
        const session = await response.json();
        if (
          active &&
          session.report &&
          !savingMessage.current &&
          !resumedSessions.current.has(sessionId!)
        ) {
          resumedSessions.current.add(sessionId!);
          sessionStorage.setItem(resumeKey, "1");
          await append({
            role: "user",
            content:
              "我已完成刚才由你创建的训练。请读取最新报告，并继续推进原目标；不要重复创建训练。",
          });
        }
      } catch {
        /* The task remains waiting; the next check can recover. */
      }
    }
    void check();
    const timer = window.setInterval(() => void check(), 12000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [messages, role, restored, status, append, accountId]);

  if (!ready) return null;
  const busy = status === "streaming" || status === "submitted";
  const lastAction = [...messages]
    .reverse()
    .flatMap((message) => message.toolInvocations ?? [])
    .find((invocation) => invocation.state === "result");
  const lastResult =
    lastAction?.state === "result" ? (lastAction.result as AgentAction) : null;
  const mood: MascotMood =
    busy || pendingMessage || uploading
      ? "working"
      : error || uploadError
        ? "error"
        : ["wait_for_student_answer", "wait_for_resume_upload"].includes(
              lastResult?.action ?? "",
            )
          ? "waiting"
          : lastResult?.ok && lastResult.action
            ? "success"
            : open
              ? "listening"
              : "idle";

  async function uploadResume(file: File, jobId: string, jobTitle: string) {
    if (!accountId || uploading) return;
    setUploading(true);
    setUploadError("");
    try {
      if (file.size > 10 * 1024 * 1024)
        throw new Error("简历不能超过 10 MB，请压缩后重试。");
      const data = new FormData();
      data.append("file", file);
      const base = `/api/v1/students/${encodeURIComponent(accountId)}`;
      const extractedResponse = await fetch(`${base}/resume-extract`, {
        method: "POST",
        body: data,
      });
      const extracted = await extractedResponse.json();
      if (!extractedResponse.ok)
        throw new Error(extracted.detail ?? "简历文本提取失败");
      const analysisResponse = await fetch(`${base}/resume-analysis`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          resume_name: extracted.resume_name,
          resume_text: extracted.extracted_text,
          target_job: jobTitle,
        }),
      });
      const analysis = await analysisResponse.json();
      if (!analysisResponse.ok)
        throw new Error(analysis.detail ?? "简历分析失败");
      const saved = await fetch(`${base}/resume-draft`, { cache: "no-store" });
      if (!saved.ok)
        throw new Error("简历已解析但尚未保存成功，请重新上传后再投递。");
      setUploadedJobId(jobId);
      await append({
        role: "user",
        content: `简历已上传并解析完成，请继续我之前要求的岗位 ${jobId} 投递。`,
      });
    } catch (cause) {
      setUploadError(
        cause instanceof Error ? cause.message : "上传失败，请重试。",
      );
    } finally {
      setUploading(false);
    }
  }

  async function sendMessage(content: string) {
    if (!restored || savingMessage.current) return;
    savingMessage.current = true;
    const draft: Message = { id: crypto.randomUUID(), role: "user", content, createdAt: new Date() };
    setPendingMessage(draft);
    setInput("");
    setTaskError("");
    try {
      if (!taskId && taskStorageUnavailable.current) {
        setTaskError("服务端任务暂不可用，当前可以查询。对话暂存在本标签页。");
        void append(draft, { body: { taskId: "" } });
        return;
      }
      let id = taskId;
      let history = messages;
      if (!id) {
        const task = await createTask(accountId, false);
        id = task.task_id;
        const savedHistory = taskHistory(task);
        if (savedHistory.length) {
          history = savedHistory;
          for (const message of history)
            for (const invocation of message.toolInvocations ?? [])
              seenActions.current.add(invocation.toolCallId);
          setMessages(history);
        }
        setTaskId(id);
        setTaskState(task);
        lastSaved.current = { taskId: id, body: messageSnapshot(savedHistory) };
        if (task.phase === "paused") throw new Error("任务已暂停");
      }
      await persistMessages(id, messageSnapshot([...history, draft]));
      if (history.length >= 30) setMessages(history.slice(-29));
      void append(draft, { body: { taskId: id } });
    } catch {
      setInput(content);
      setTaskError("消息尚未发送，内容已保留，请重试。");
    } finally {
      setPendingMessage(null);
      savingMessage.current = false;
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const content = input.trim();
    if (!content || busy || taskState?.phase === "paused" || taskChanging) return;
    void sendMessage(content);
  }

  async function controlTask(action: "pause" | "resume" | "change_goal") {
    if (!taskId || taskChanging || savingMessage.current) return;
    const goal = goalDraft.trim();
    if (action === "change_goal" && !goal) {
      setTaskError("请先填写新的目标。");
      return;
    }
    setTaskChanging(true);
    setTaskError("");
    if (action === "pause" && busy) stop();
    try {
      const response = await fetch(
        `/api/v1/platform-agent/tasks/${encodeURIComponent(taskId)}/control`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-AdaptLink-Account": accountId },
          body: JSON.stringify({
            action,
            ...(action === "change_goal" ? { goal } : {}),
          }),
        },
      );
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "任务修改失败");
      setTaskState(data.task);
      if (action === "change_goal") {
        setEditingGoal(false);
        await sendMessage(
          `我的任务目标已改为：${goal}。请按新目标检查现有成果、重新安排尚未完成的步骤并继续执行。`,
        );
      } else if (action === "resume") {
        await sendMessage(
          "请根据已保存的目标和步骤核对平台状态，继续推进尚未完成的部分。",
        );
      }
    } catch (cause) {
      setTaskError(cause instanceof Error ? cause.message : "任务修改失败");
    } finally {
      setTaskChanging(false);
    }
  }

  function close() {
    setOpen(false);
    triggerRef.current?.focus();
  }

  async function newTask() {
    if (!restored || busy || savingMessage.current || taskChanging) return;
    setTaskChanging(true);
    if (taskId) {
      try {
        await saveChain.current;
        const task = await createTask(accountId, true);
        lastSaved.current = { taskId: task.task_id, body: messageSnapshot([]) };
        setTaskId(task.task_id);
        setTaskState(task);
        setTaskError("");
      } catch {
        setTaskError("暂时无法开始新任务，请稍后重试。");
        return;
      } finally {
        setTaskChanging(false);
      }
    }
    setMessages([]);
    setInput("");
    seenActions.current.clear();
    resumedSessions.current.clear();
    setUploadError("");
    setUploadedJobId("");
    setEditingGoal(false);
    setGoalDraft("");
    setTaskChanging(false);
    inputRef.current?.focus();
  }

  const widget = (
    <div
      data-ui="agent-widget"
      data-desktop-agent={desktopStyle || undefined}
      className={styles.root}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) close();
      }}
    >
      {open && (
        <section
          data-ui="agent-panel"
          className={styles.panel}
          role="dialog"
          aria-label="链仔平台助手"
        >
          <header className={styles.header}>
            <span className={styles.portrait}>
              <PixelLinkMascot mood={mood} size={48} />
            </span>
            <div className={styles.identity}>
              <strong>链仔</strong>
              <span>AdaptLink 平台助手</span>
            </div>
            <button
              className={styles.minimize}
              type="button"
              onClick={() => void newTask()}
              disabled={!restored || busy || uploading || !!pendingMessage || taskChanging}
              aria-label="开始新任务"
              title="开始新任务"
            >
              <Plus size={18} />
            </button>
            <button
              className={styles.minimize}
              type="button"
              onClick={close}
              aria-label="收起链仔"
            >
              <Minimize2 size={18} />
            </button>
          </header>
          <div
            className={styles.conversation}
            ref={conversationRef}
            aria-live="polite"
          >
            {taskState &&
              (taskState.goal ||
                taskState.plan.length > 0 ||
                taskState.actions.length > 0) && (
                <section className={styles.taskBoard} aria-label="当前任务进度">
                  <div className={styles.taskHeading}>
                    <strong>{taskState.goal || "当前任务"}</strong>
                    <span>
                      {phaseLabels[taskState.phase] ?? taskState.phase}
                    </span>
                  </div>
                  {taskState.plan.length > 0 && (
                    <ol className={styles.taskSteps}>
                      {taskState.plan.map((item, index) => (
                        <li key={`${taskState.revision}-${index}`}>
                          <span>
                            {index + 1}. {item.title}
                          </span>
                          <small>
                            {stepLabels[item.status] ?? item.status}
                          </small>
                        </li>
                      ))}
                    </ol>
                  )}
                  {taskState.actions.some(
                    (action) =>
                      action.revision === taskState.revision &&
                      (action.status === "started" ||
                        action.status === "needs_review"),
                  ) && (
                    <p className={styles.taskNotice}>
                      有操作需要核对结果，链仔会先检查平台记录。
                    </p>
                  )}
                  {taskState.phase === "paused" && (
                    <p className={styles.taskNotice}>
                      新操作已暂停；刚才已经发出的请求可能仍需核对结果。
                    </p>
                  )}
                  {taskState.actions.some(
                    (action) => action.revision === taskState.revision,
                  ) && (
                    <div className={styles.actionHistory}>
                      <strong>最近操作</strong>
                      {taskState.actions
                        .filter(
                          (action) => action.revision === taskState.revision,
                        )
                        .slice(0, 4)
                        .map((action) => (
                          <div key={action.action_key}>
                            <span>
                              {toolLabels[action.tool_name] ?? action.tool_name}
                            </span>
                            <small>
                              {stepLabels[action.status] ?? action.status}
                            </small>
                          </div>
                        ))}
                    </div>
                  )}
                  <div className={styles.taskControls}>
                    <button
                      type="button"
                      onClick={() =>
                        void controlTask(
                          taskState.phase === "paused" ? "resume" : "pause",
                        )
                      }
                      disabled={taskChanging || !!pendingMessage}
                    >
                      {taskState.phase === "paused" ? (
                        <Play size={13} />
                      ) : (
                        <Pause size={13} />
                      )}
                      {taskState.phase === "paused" ? "恢复并继续" : "暂停"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setGoalDraft(taskState.goal);
                        setEditingGoal((value) => !value);
                      }}
                      disabled={taskChanging || busy || !!pendingMessage}
                    >
                      调整目标
                    </button>
                  </div>
                  {editingGoal && (
                    <form
                      className={styles.goalForm}
                      onSubmit={(event) => {
                        event.preventDefault();
                        void controlTask("change_goal");
                      }}
                    >
                      <label htmlFor="agent-goal-input">新的任务目标</label>
                      <textarea
                        id="agent-goal-input"
                        value={goalDraft}
                        onChange={(event) => setGoalDraft(event.target.value)}
                        maxLength={200}
                        rows={2}
                      />
                      <button
                        type="submit"
                        disabled={taskChanging || busy || !goalDraft.trim()}
                      >
                        保存并继续
                      </button>
                    </form>
                  )}
                </section>
              )}
            <p className={styles.greeting}>{greetings[role]}</p>
            {messages.map((message) => (
              <div
                key={message.id}
                className={
                  message.role === "user"
                    ? styles.userMessage
                    : styles.agentMessage
                }
              >
                {message.content && <p>{message.content}</p>}
                {(message.toolInvocations ?? []).map((invocation) => {
                  if (invocation.state !== "result")
                    return (
                      <p key={invocation.toolCallId} className={styles.status}>
                        正在执行平台操作…
                      </p>
                    );
                  const result = invocation.result as AgentAction;
                  if (result?.action === "plan" && result.steps)
                    return (
                      <div key={invocation.toolCallId} className={styles.plan}>
                        <strong>{result.goal}</strong>
                        <ol>
                          {result.steps.map((step, index) => (
                            <li key={index}>{step}</li>
                          ))}
                        </ol>
                      </div>
                    );
                  return (
                    <div
                      key={invocation.toolCallId}
                      className={
                        result?.ok ? styles.toolResult : styles.toolError
                      }
                    >
                      {result?.ok ? (
                        <span>
                          {result.action === "application_submitted"
                            ? "已投递并核验"
                            : result.action ===
                                "application_submitted_unverified"
                              ? "已提交，核验待完成"
                              : result.action === "wait_for_resume_upload"
                                ? "等待上传简历"
                                : (toolLabels[invocation.toolName] ??
                                  "平台操作已完成")}
                        </span>
                      ) : (
                        <span>{result?.error ?? "操作未完成"}</span>
                      )}
                      {result?.message && <span>{result.message}</span>}
                      {result?.href?.startsWith(`/${role}/`) && (
                        <a href={result.href}>查看对应页面</a>
                      )}
                      {role === "student" &&
                        result?.action === "wait_for_resume_upload" &&
                        result.jobId &&
                        result.jobTitle &&
                        invocation.toolCallId === lastAction?.toolCallId &&
                        uploadedJobId !== result.jobId && (
                          <label className={styles.upload}>
                            上传简历并继续投递
                            <input
                              type="file"
                              accept=".pdf,.docx,.txt"
                              disabled={uploading || busy || !!pendingMessage || taskChanging}
                              onChange={(event) => {
                                const file = event.target.files?.[0];
                                if (file)
                                  void uploadResume(
                                    file,
                                    result.jobId!,
                                    result.jobTitle!,
                                  );
                              }}
                            />
                          </label>
                        )}
                      {result?.action === "wait_for_resume_upload" &&
                        uploadedJobId === result.jobId && (
                          <span>简历已保存；后续投递结果以最新消息为准。</span>
                        )}
                    </div>
                  );
                })}
              </div>
            ))}
            {!restored && <p className={styles.status} role="status">正在读取上次对话…</p>}
            {pendingMessage && !messages.some(message => message.id === pendingMessage.id) && (
              <div className={styles.userMessage}><p>{pendingMessage.content}</p></div>
            )}
            {pendingMessage && <p className={styles.status} role="status">正在发送…</p>}
            {status === "submitted" && <p className={styles.status}>已发送，等待链仔响应…</p>}
            {status === "streaming" && <p className={styles.status}>链仔正在核对并执行…</p>}
            {error && (
              <p className={styles.toolError} role="alert">
                这次任务没有完成，请重试当前要求。
              </p>
            )}
            {taskError && (
              <p className={styles.toolError} role="alert">
                {taskError}
              </p>
            )}
            {uploadError && (
              <p className={styles.toolError} role="alert">
                {uploadError}
              </p>
            )}
          </div>
          <div className={styles.composer}>
            {messages.length === 0 && (
              <div className={styles.prompts}>
                {prompts[role].map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => {
                      setInput(prompt);
                      inputRef.current?.focus();
                    }}
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            )}
            <form onSubmit={submit} className={styles.form}>
              <label htmlFor={`agent-input-${role}`} className="sr-only">
                告诉链仔你想完成什么
              </label>
              <textarea
                id={`agent-input-${role}`}
                ref={inputRef}
                value={input}
                onChange={handleInputChange}
                rows={2}
                maxLength={12000}
                disabled={taskState?.phase === "paused" || taskChanging || !!pendingMessage}
                placeholder={
                  taskState?.phase === "paused"
                    ? "恢复任务后继续"
                    : "说出目标，链仔会按步骤操作…"
                }
                onKeyDown={(event) => {
                  if (
                    event.key === "Enter" &&
                    !event.shiftKey &&
                    !event.nativeEvent.isComposing
                  ) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}
              />
              {busy ? (
                <button type="button" onClick={stop} aria-label="停止当前回答">
                  <Square size={17} />
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={
                    !input.trim() ||
                    !restored ||
                    !!pendingMessage ||
                    taskState?.phase === "paused" ||
                    taskChanging
                  }
                  aria-label="发送给链仔"
                >
                  <ArrowUp size={20} />
                </button>
              )}
            </form>
            <p className={styles.hint}>Enter 发送，Shift + Enter 换行</p>
          </div>
        </section>
      )}
      <button
        data-ui="agent-trigger"
        ref={triggerRef}
        type="button"
        className={styles.trigger}
        onClick={() => setOpen((value) => !value)}
        aria-label={open ? "收起链仔" : "打开链仔平台助手"}
        aria-expanded={open}
        title={desktopStyle ? (open ? "收起链仔" : "问链仔") : undefined}
      >
        <PixelLinkMascot mood={mood} size={52} />
        {!desktopStyle && (dockId ? <span>问链仔</span> : !open && <span>让链仔帮忙</span>)}
      </button>
    </div>
  );
  return dock ? createPortal(widget, dock) : widget;
}
