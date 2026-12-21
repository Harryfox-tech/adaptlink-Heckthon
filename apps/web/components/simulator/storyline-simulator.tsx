"use client";

import { StudentPageHeader } from "@/components/student/student-page-header";
import { StudentAbilitySummary } from "@/components/student/student-ability-summary";
import { PixelScene } from "@/components/student/pixel-scene";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Shuffle, Target } from "lucide-react";
import {
  actSimulationAgent,
  ApiError,
  getInterview,
  replyToInterview,
  startInterview,
  startSimulationAgent,
  talkSimulationEpisode,
} from "@/lib/api/client";
import { RecalledMemory, SimulationEpisode } from "@/lib/types";
import { AgentReasoningPanel } from "@/components/simulator/agent-reasoning-panel";
import { RecalledMemoriesPanel } from "@/components/simulator/recalled-memories-panel";
import { AgentReviewList } from "@/components/simulator/agent-review-list";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { labelEpisodeStatus } from "@/lib/ui-labels";
import { useStudentSession } from "@/components/student/student-session-provider";
import { growthExamples, interviewExamples, practiceFocusSituation, readPracticeFocus, type GrowthTopic, type PracticeFocus } from "@/lib/practice-setup";
import { PracticeMaterialImport } from "./practice-material-import";

export function StorylineSimulator({
  title,
  description,
  simulationType,
  defaultTarget,
  initialSituation = "",
  jobId,
}: {
  title: string;
  description: string;
  simulationType: "growth" | "job";
  defaultTarget: string;
  initialSituation?: string;
  jobId?: string;
}) {
  const { studentId } = useStudentSession();
  const [targetRole, setTargetRole] = useState(defaultTarget);
  const [goalContext, setGoalContext] = useState(initialSituation);
  const [growthTopic, setGrowthTopic] = useState<GrowthTopic>("team");
  const [selectedExample, setSelectedExample] = useState("");
  const [focus, setFocus] = useState<PracticeFocus | null>(null);
  const [focusLoading, setFocusLoading] = useState(simulationType === "job");
  const [focusFailed, setFocusFailed] = useState(false);
  const [showFocus, setShowFocus] = useState(false);
  const [personalStrength, setPersonalStrength] = useState("");
  const [challengeBoundary, setChallengeBoundary] = useState("");
  const [successSignal, setSuccessSignal] = useState("");
  const [episode, setEpisode] = useState<SimulationEpisode | null>(null);
  const [answerInput, setAnswerInput] = useState("");
  const [talkInput, setTalkInput] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [loading, setLoading] = useState(false);
  const [reasoningTrace, setReasoningTrace] = useState<string[]>([]);
  const [recalledMemories, setRecalledMemories] = useState<RecalledMemory[]>(
    [],
  );
  const [agentEngine, setAgentEngine] = useState<string>("mock");
  const isInterview = simulationType === "job";
  const examples = isInterview ? interviewExamples : growthExamples;
  const focusItems = focus?.items.filter(item => item.kind !== "job" || targetRole.trim() === focus.target_job) ?? [];

  useEffect(() => {
    if (!isInterview) return;
    const controller = new AbortController();
    void readPracticeFocus(controller.signal, jobId).then(value => {
      if (!controller.signal.aborted) setFocus(value);
    })
      .catch(() => { if (!controller.signal.aborted) setFocusFailed(true); })
      .finally(() => { if (!controller.signal.aborted) setFocusLoading(false); });
    return () => controller.abort();
  }, [isInterview, jobId]);

  function selectExample(example: typeof examples[number]) {
    setSelectedExample(example.id);
    setGoalContext(`${example.title}。\n${example.brief}`);
    if (example.id === "team" || example.id === "mentor" || example.id === "project") {
      setGrowthTopic(example.id);
    }
  }

  const latestTurn = useMemo(
    () =>
      episode?.turns.length ? episode.turns[episode.turns.length - 1] : null,
    [episode],
  );

  const targetSummary = [
    `${isInterview ? "目标岗位" : "目标角色"}：${targetRole.trim()}`,
    `场景目标：${goalContext.trim() || (isInterview ? "围绕目标岗位做一次求职面试" : "在日常成长情境中完成一次关键任务")}`,
    ...(!isInterview ? [
      personalStrength.trim() && `优势证据：${personalStrength.trim()}`,
      challengeBoundary.trim() && `挑战边界：${challengeBoundary.trim()}`,
      successSignal.trim() && `成功标准：${successSignal.trim()}`,
    ].filter(Boolean) : []),
  ].join("；");

  const runRequest = async <T,>(task: () => Promise<T>) => {
    setLoading(true);
    setError(null);
    try {
      return await task();
    } finally {
      setLoading(false);
    }
  };

  const appendTraceLine = (line: string) => {
    setReasoningTrace((prev) => (prev.includes(line) ? prev : [...prev, line]));
  };

  const startEpisode = async () => {
    if (loading) return;
    if (!targetRole.trim()) {
      setError(isInterview ? "请先填写目标岗位。" : "请先填写目标角色。");
      return;
    }
    try {
      setReasoningTrace([]);
      const created = await runRequest(async () => {
        if (isInterview) return startInterview(targetRole.trim(), goalContext.trim(), jobId);
        const result = await startSimulationAgent(
          {
            studentId,
            simulationType,
            target: targetSummary,
          },
          { onTrace: appendTraceLine },
        );
        setReasoningTrace(result.reasoningTrace);
        setRecalledMemories(result.recalledMemories);
        setAgentEngine(result.engine);
        return result.episode;
      });
      setEpisode(created);
      setAnswerInput("");
      setTalkInput("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "启动剧情失败");
    }
  };

  const submitInterviewReply = async (text: string, action: "answer" | "clarify") => {
    if (!episode) return;
    try {
      const updated = await runRequest(() => replyToInterview(episode, text, action));
      setEpisode(updated);
      if (action === "answer") setAnswerInput("");
      else setTalkInput("");
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        const latest = await getInterview(episode.episodeId).catch(() => null);
        if (latest) setEpisode(latest);
        if (latest && latest.currentStage !== episode.currentStage) setAnswerInput("");
      }
      setError(e instanceof Error ? e.message : "面试暂未更新，请重试。");
    }
  };

  const submitTurn = async () => {
    if (loading || !episode || !answerInput.trim()) return;
    if (isInterview) return submitInterviewReply(answerInput.trim(), "answer");
    try {
      const next = await runRequest(async () => {
        const result = await actSimulationAgent(
          episode.episodeId,
          answerInput.trim(),
          {
            onTrace: appendTraceLine,
          },
        );
        setReasoningTrace(result.reasoningTrace);
        setRecalledMemories(
          result.recalledMemories.length
            ? result.recalledMemories
            : recalledMemories,
        );
        setAgentEngine(result.engine);
        return result.episode;
      });
      setEpisode(next);
      setAnswerInput("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "提交回合失败");
    }
  };

  const askRole = async () => {
    if (loading || !episode || !talkInput.trim()) return;
    if (isInterview) return submitInterviewReply(talkInput.trim(), "clarify");
    try {
      const response = await runRequest(() =>
        talkSimulationEpisode(episode.episodeId, talkInput.trim()),
      );
      setEpisode({ ...episode, dialogue: response.dialogue });
      setTalkInput("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "角色追问失败");
    }
  };

  const submitChoice = async (choice: string) => {
    if (loading || !episode || !choice.trim()) return;
    try {
      setAnswerInput(choice);
      const next = await runRequest(async () => {
        const result = await actSimulationAgent(
          episode.episodeId,
          choice.trim(),
          {
            onTrace: appendTraceLine,
          },
        );
        setReasoningTrace(result.reasoningTrace);
        setRecalledMemories(
          result.recalledMemories.length
            ? result.recalledMemories
            : recalledMemories,
        );
        setAgentEngine(result.engine);
        return result.episode;
      });
      setEpisode(next);
      setAnswerInput("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "提交选择失败");
    }
  };

  const statusTips = latestTurn?.aggregate.recommendations?.slice(0, 3) ?? [
    "保持表达结构化",
    "先给结论再补证据",
    "每轮回答控制在3点以内",
  ];
  const activeEvent = episode?.currentEvent;
  const transcript = episode?.dialogue ?? [];
  const currentQuestionIndex = isInterview && activeEvent
    ? transcript.map(message => message.speaker === "npc" ? message.content : null).lastIndexOf(activeEvent.openingLine)
    : -1;
  const visibleDialogue = currentQuestionIndex >= 0 ? transcript.slice(currentQuestionIndex) : transcript;
  const eventChoices: string[] =
    isInterview || episode?.status === "completed" ? [] : (activeEvent?.choices ?? []);
  const currentNarrative = latestTurn
    ? `你本轮选择：${latestTurn.choice}\n\n${latestTurn.narrative}`
    : (activeEvent?.openingLine ??
      "请开始剧情，系统会生成当前事件与角色冲突。");
  const statusCards = [
    {
      label: "信心",
      value: episode?.state.confidence ?? 0,
      color: "from-cyan-400 to-blue-500",
    },
    {
      label: "压力",
      value: episode?.state.pressure ?? 0,
      color: "from-amber-400 to-orange-500",
    },
    {
      label: "精力",
      value: episode?.state.energy ?? 0,
      color: "from-emerald-400 to-lime-500",
    },
    {
      label: "准备度",
      value: episode?.state.readiness ?? 0,
      color: "from-sky-400 to-cyan-500",
    },
  ];

  const answerFramework = [
    "【回答框架】",
    activeEvent?.title ? `问题主题：${activeEvent.title}` : "问题主题：—",
    "",
    "1) 结论（先给一句话答案）",
    "2) 拆解（2-3 点要点，按重要性排序）",
    "3) 证据（STAR：情境-任务-行动-结果，用数据/事实）",
    "4) 风险与权衡（你考虑到的边界/取舍）",
    "5) 复盘与下一步（如果再来一次你会如何优化）",
  ].join("\n");

  const copyFramework = async () => {
    try {
      await navigator.clipboard.writeText(answerFramework);
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    } catch {
      setError("复制失败：请检查浏览器权限或手动复制。");
    }
  };

  const completed = episode?.status === "completed";
  const [showHints, setShowHints] = useState(false);
  const [interaction, setInteraction] = useState<"answer" | "question">(
    "answer",
  );
  const playerAction = loading
    ? interaction === "question"
      ? "speaking"
      : "thinking"
    : completed
      ? "celebrate"
      : answerInput || talkInput
        ? "typing"
        : episode
          ? "listening"
          : "idle";
  const npcAction = loading
    ? "thinking"
    : completed
      ? "celebrate"
      : answerInput || talkInput
        ? "listening"
        : episode
          ? "speaking"
          : "idle";
  const characters = (
    <PixelScene
      compact={Boolean(episode)}
      npcName={
        activeEvent?.npcRole ||
        (simulationType === "job" ? "面试官" : "成长伙伴")
      }
      playerAction={playerAction}
      npcAction={npcAction}
      message={
        loading
          ? isInterview ? "正在为这场面试准备下一步…" : "正在根据你的行动推进剧情，请稍等…"
          : completed
            ? "这一段练习完成了。一起看看你做得怎么样。"
            : episode
              ? isInterview ? "听完面试官的问题，再用自己的话回答。" : "先了解对方的想法，再给出你的选择。"
              : "准备好后，我们会在你的专属情境里见面。"
      }
    />
  );
  return (
    <div className="space-y-6">
      <StudentPageHeader
        title={title}
        description={description}
        image={simulationType === "growth" ? "growth" : "career"}
      />
      {error && !episode && (
        <div role="alert" className="student-error">
          {error}
        </div>
      )}
      {!episode && characters}
      {!episode ? (
        <div className="student-simulator-layout">
          <section className="student-section">
            <div className="student-section-head">
              <div>
                <h2>这一次，你想练习什么？</h2>
                <p>{isInterview ? "从例题选个方向，也可以写自己的经历或岗位要求。面试官会据此出题，再根据你的回答追问。" : "选一个情境，或导入自己的任务材料。"}</p>
              </div>
            </div>
            <div className="student-practice-examples" aria-label={isInterview ? "面试例题" : "成长情境"}>
              {examples.map((example) => (
                <button
                  type="button"
                  key={example.id}
                  aria-pressed={selectedExample === example.id}
                  disabled={loading}
                  onClick={() => selectExample(example)}
                >
                  <strong>{example.title}</strong>
                  <span>{example.brief}</span>
                </button>
              ))}
            </div>
            {isInterview ? <>
              <div className="student-practice-actions">
                <button className="student-secondary" type="button" disabled={loading} onClick={() => {
                  const pool = interviewExamples.filter(example => example.id !== selectedExample);
                  selectExample(pool[Math.floor(Math.random() * pool.length)]);
                }}><Shuffle size={15} /> 随机抽题</button>
                <button className="student-secondary" type="button" disabled={loading} aria-expanded={showFocus} onClick={() => setShowFocus(v => !v)}>
                  <Target size={15} /> 按能力与简历匹配
                </button>
              </div>
              {showFocus && <div className="student-practice-focus" aria-label="推荐练习方向">
                {focusLoading ? <p role="status">正在读取你的练习与简历线索…</p> : focusFailed
                  ? <p>暂时无法读取技能建议，可以先选例题。</p> : focusItems.length
                    ? focusItems.map(item => <div key={item.kind + item.skill}>
                      <button className="student-text-link" type="button" disabled={loading} onClick={() => {
                        setSelectedExample("");
                        setGoalContext(practiceFocusSituation(item));
                      }}>练习{item.skill}</button>
                      <p>{item.reason} <Link className="student-text-link" href={item.source}>查看依据</Link></p>
                    </div>)
                    : <p>还没有能用于匹配的记录。可以先选例题，或到<Link className="student-text-link" href="/student/simulators/lab">能力训练室</Link>完成一次独立练习。</p>}
              </div>}
            </> : <PracticeMaterialImport mode={growthTopic} onModeChange={setGrowthTopic} disabled={loading}
              onUse={situation => { setGoalContext(situation); setSelectedExample(""); }} />}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void startEpisode();
              }}
            >
              <fieldset disabled={loading} className="student-form-grid">
                <div className="full">
                  <label htmlFor="sim-target">{isInterview ? "目标岗位" : "目标角色"}</label>
                  <Input
                    id="sim-target"
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                    required
                    maxLength={100}
                  placeholder={isInterview ? "例如：数据分析实习生" : defaultTarget}
                  />
                  {isInterview && focus?.target_job && focus.target_job !== targetRole &&
                    <button className="student-text-link mt-2" type="button" onClick={() => setTargetRole(focus.target_job!.slice(0,100))}>
                      使用已保存的目标：{focus.target_job}
                    </button>}
                </div>
                <div className="full">
                  <label htmlFor="sim-goal">想练习的情境</label>
                  <Textarea
                    id="sim-goal"
                    value={goalContext}
                    maxLength={1600}
                    rows={isInterview ? 3 : 4}
                    onChange={(e) => { setGoalContext(e.target.value); setSelectedExample(""); }}
                    placeholder={isInterview ? "选填。例如：我做过校园活动数据分析，希望练习讲清留存指标和自己的贡献。" : "例如：项目进度落后，我需要与组员协商新的分工。"}
                  />
                </div>
                {!isInterview && <details className="full student-practice-options"><summary>补充练习条件（选填）</summary>
                <div className="student-form-grid">
                <div>
                  <label htmlFor="sim-strength">可以用上的优势（选填）</label>
                  <Input
                    id="sim-strength"
                    maxLength={200}
                    value={personalStrength}
                    onChange={(e) => setPersonalStrength(e.target.value)}
                    placeholder="如：擅长数据分析，有项目经验"
                  />
                </div>
                <div>
                  <label htmlFor="sim-challenge">希望突破的难点（选填）</label>
                  <Input
                    id="sim-challenge"
                    maxLength={200}
                    value={challengeBoundary}
                    onChange={(e) => setChallengeBoundary(e.target.value)}
                    placeholder="如：被追问时容易紧张"
                  />
                </div>
                <div className="full">
                  <label htmlFor="sim-success">你期待的结果（选填）</label>
                  <Input
                    id="sim-success"
                    maxLength={200}
                    value={successSignal}
                    onChange={(e) => setSuccessSignal(e.target.value)}
                    placeholder="如：清楚表达立场，形成双方认可的方案"
                  />
                </div>
                </div></details>}
                <div className="full">
                  <button type="submit" className="student-primary">
                    {isInterview ? (loading ? "正在生成面试题…" : "生成面试，开始模拟") : (loading ? "正在准备你的情境…" : "生成情境，开始练习")}
                  </button>
                </div>
              </fieldset>
            </form>
          </section>
          <aside className="student-section student-simulation-help">
            <h2>{isInterview ? "四轮面试怎么进行" : "按照自己的节奏来"}</h2>
            {isInterview ? <ol>
              <li>根据岗位和你提供的背景生成首题。</li>
              <li>从你的回答里找细节，继续追问。</li>
              <li>需要时，向面试官确认题目条件。</li>
              <li>答完四题后，按整场问答综合评估。</li>
            </ol> : <><ol>
              <li>设置目标，生成专属剧情。</li>
              <li>先听角色发问，不清楚可以追问。</li>
              <li>选择行动，或写出自己的答案。</li>
              <li>查看反馈，尝试下一种做法。</li>
            </ol>
            <p className="text-sm leading-7">
              没有唯一的标准答案。把理由说清楚，比选择一个“完美答案”更有价值。
            </p></>}
          </aside>
        </div>
      ) : (
        <div className="student-simulator-layout">
          <div className="space-y-6">
            <section className="student-section" aria-busy={loading}>
              <div className="student-section-head">
                <div>
                  <p>
                    第 {episode.currentStage} /{" "}
                    {episode.totalStagesDynamic || episode.totalStages} {isInterview ? "题" : "阶段"} ·{" "}
                    {labelEpisodeStatus(episode.status)}
                  </p>
                  <h2>{activeEvent?.title || (isInterview ? "本场面试结束" : "本次练习回顾")}</h2>
                </div>
                {completed && (
                  <button
                    type="button"
                    className="student-secondary"
                    onClick={() => {
                      setEpisode(null);
                      setAnswerInput("");
                      setTalkInput("");
                    }}
                  >
                    {isInterview ? "再生成一场" : "再练一个情境"}
                  </button>
                )}
              </div>
              {activeEvent && (
                <p className="text-sm leading-7 mb-4">
                  {activeEvent.description}
                </p>
              )}
              {latestTurn && !isInterview && (
                <div className="student-message mb-4">
                  <small>上一轮的行动与结果</small>
                  {currentNarrative}
                </div>
              )}
              <div className="student-conversation" aria-label={isInterview ? "本场面试对话" : "情境对话"}>
                {episode.dialogue.length ? (
                  visibleDialogue.map((msg, i) => (
                    <article
                      className={`student-message ${msg.speaker === "user" ? "student-message-user" : ""}`}
                      key={i}
                    >
                      <small>
                        {msg.speaker === "user"
                          ? "你"
                          : isInterview ? "面试官" : activeEvent?.npcRole || "剧情角色"}
                      </small>
                      {msg.content}
                    </article>
                  ))
                ) : (
                  <article className="student-message">
                    <small>{activeEvent?.npcRole || "剧情角色"}</small>
                    {activeEvent?.openingLine}
                  </article>
                )}
              </div>
              {characters}
              {completed && episode.ending && !isInterview && (
                <div className="student-ending">
                  <h2>{episode.ending.title}</h2>
                  <p>{episode.ending.summary}</p>
                  <ul>
                    {episode.ending.nextSteps.map((step) => (
                      <li key={step}>{step}</li>
                    ))}
                  </ul>
                  <a
                    className="student-text-link"
                    href="/student/simulators/history"
                  >
                    查看练习记录 →
                  </a>
                </div>
              )}
              {!completed && (
                <>
                  <div
                    className="student-composer-tabs"
                    role="group"
                    aria-label="互动方式"
                  >
                    <button
                      type="button"
                      aria-pressed={interaction === "answer"}
                      onClick={() => setInteraction("answer")}
                    >
                      {isInterview ? "回答面试题" : "作出行动"}
                    </button>
                    <button
                      type="button"
                      aria-pressed={interaction === "question"}
                      onClick={() => setInteraction("question")}
                    >
                      先问问对方
                    </button>
                  </div>
                  {interaction === "answer" ? (
                    <>
                      {eventChoices.length > 0 && (
                        <>
                          <p className="text-xs mt-5">
                            选一项直接行动，或在下方自由回答
                          </p>
                          <div className="student-choice-grid">
                            {eventChoices.map((choice, i) => (
                              <button
                                className="student-choice"
                                type="button"
                                disabled={loading}
                                onClick={() => void submitChoice(choice)}
                                key={i}
                              >
                                <span className="student-choice-index">
                                  {String.fromCharCode(65 + i)}
                                </span>
                                {choice}
                              </button>
                            ))}
                          </div>
                        </>
                      )}
                      <label
                        className="text-sm font-semibold"
                        htmlFor="sim-answer"
                      >
                        你的回答
                      </label>
                      <Textarea
                        id="sim-answer"
                        className="mt-2 min-h-36"
                        value={answerInput}
                        maxLength={isInterview ? 5000 : undefined}
                        disabled={loading}
                        onChange={(e) => setAnswerInput(e.target.value)}
                        onKeyDown={(e) => {
                          if (
                            (e.ctrlKey || e.metaKey) &&
                            e.key === "Enter" &&
                            !e.nativeEvent.isComposing
                          ) {
                            e.preventDefault();
                            void submitTurn();
                          }
                        }}
                        placeholder={isInterview ? "用自己的经历或判断回答面试官。" : "你会怎么做？写下理由、行动和预期结果。"}
                      />
                      <div className="flex flex-wrap items-center justify-between gap-3 mt-3">
                        <button
                          type="button"
                          className="student-text-link"
                          aria-expanded={showHints}
                          onClick={() => setShowHints(!showHints)}
                        >
                          {showHints ? "收起提示" : "没有思路？看看回答提示"}
                        </button>
                        <span className="text-xs">
                          {answerInput.length} 字 · Ctrl / ⌘ + Enter 提交
                        </span>
                      </div>
                      {showHints && (
                        <div className="student-message mt-4">
                          <p>
                            先给结论 → 说明两三个理由 → 补充经历或证据 →
                            提出下一步。
                          </p>
                          <button
                            type="button"
                            className="student-text-link mt-2"
                            disabled={loading || Boolean(answerInput.trim())}
                            onClick={() =>
                              setAnswerInput(
                                "我的判断：\n\n理由与证据：\n\n具体行动：\n\n预期结果：",
                              )
                            }
                          >
                            在空白回答中插入提纲
                          </button>
                          <button
                            type="button"
                            className="student-text-link ml-4"
                            onClick={() => void copyFramework()}
                          >
                            {copied ? "已复制" : "复制完整框架"}
                          </button>
                        </div>
                      )}
                      <button
                        type="button"
                        className="student-primary mt-5"
                        disabled={loading || !answerInput.trim()}
                        onClick={() => void submitTurn()}
                      >
                        {isInterview ? (loading ? "面试官正在处理…" : episode.currentStage === episode.totalStages ? "提交回答并生成综合评估" : "提交回答，继续面试") : (loading ? "正在回应你的行动…" : "提交回答，推进剧情")}
                      </button>
                    </>
                  ) : (
                    <div className="mt-5">
                      <label
                        className="text-sm font-semibold"
                        htmlFor="sim-question"
                      >
                        向 {activeEvent?.npcRole || "角色"} 提问
                      </label>
                      <p className="text-xs my-2">
                        {isInterview ? "可以向面试官确认题意、条件或回答范围。" : "追问用于澄清情境，不会替你提交本轮行动。"}
                      </p>
                      <div className="flex flex-wrap gap-2 my-3">
                        {[
                          "你最在意的结果是什么？",
                          "能再说明一下限制条件吗？",
                        ].map((q) => (
                          <button
                            type="button"
                            className="student-secondary"
                            key={q}
                            disabled={loading}
                            onClick={() => setTalkInput(q)}
                          >
                            {q}
                          </button>
                        ))}
                      </div>
                      <Textarea
                        id="sim-question"
                        value={talkInput}
                        maxLength={isInterview ? 1000 : undefined}
                        onChange={(e) => setTalkInput(e.target.value)}
                        disabled={loading}
                        placeholder="先了解对方的需求或顾虑…"
                      />
                      <button
                        type="button"
                        className="student-primary mt-4"
                        disabled={loading || !talkInput.trim()}
                        onClick={() => void askRole()}
                      >
                        {loading ? "对方正在思考…" : "发送追问"}
                      </button>
                    </div>
                  )}
                </>
              )}
              {loading && (
                <p className="student-loading mt-4" role="status">
                  正在处理，请稍等…
                </p>
              )}
              {error && <p role="alert" className="student-error mt-4">{error}</p>}
            </section>
            {latestTurn && isInterview && <section className="student-section">
              <div className="student-section-head">
                <div><h2>整场面试综合评估</h2><p>基于本场 {episode.totalStages} 轮回答</p></div>
                <strong className="text-2xl tabular-nums">{latestTurn.aggregate.overallScore}<span className="text-xs"> / 100</span></strong>
              </div>
              <p className="text-sm leading-7 mb-4">{latestTurn.aggregate.summary}</p>
              <StudentAbilitySummary abilities={latestTurn.aggregate.abilityScores} />
              <div className="student-interview-review">
                {latestTurn.aggregate.agentReviews.map((item, index) => <article key={item.agent}>
                  <h3>{item.agent}</h3>
                  <p>{item.summary}</p>
                  {item.highlights.map(quote => <blockquote key={quote}>{quote}</blockquote>)}
                  <p><strong>下一次怎么练</strong> {latestTurn.aggregate.recommendations[index]}</p>
                </article>)}
              </div>
              <Link className="student-text-link" href="/student/simulators/history">查看练习记录</Link>
            </section>}
            {latestTurn && !isInterview && (
              <>
                <section className="student-section">
                  <div className="student-section-head">
                    <h2>这一轮的能力反馈</h2>
                  </div>
                  <StudentAbilitySummary
                    abilities={latestTurn.aggregate.abilityScores}
                  />
                </section>
                <AgentReviewList reviews={latestTurn.aggregate.agentReviews} />
              </>
            )}
          </div>
          {isInterview ? <aside className="student-section student-simulation-help">
            <h2>{episode.target}</h2>
            <ol className="student-interview-steps">
              {["岗位理解", "经历与证据", "分析与取舍", "表达与协作"].map((step, index) => (
                <li key={step} aria-current={!completed && episode.currentStage === index + 1 ? "step" : undefined}>
                  {step} {(completed || episode.currentStage > index + 1) && <span>已回答</span>}
                </li>
              ))}
            </ol>
            <p className="text-sm leading-6">{completed ? "复盘里的引文可在本场对话中核对。" : "每次回答都会进入最终复盘。"}</p>
          </aside> : <aside className="space-y-5">
            <section className="student-section">
              <div className="student-section-head">
                <div>
                  <h2>情境中的当前状态</h2>
                  <p>模拟角色状态，随你的行动变化</p>
                </div>
              </div>
              <div className="student-ability-list">
                {statusCards.map((item) => (
                  <div className="student-ability-item" key={item.label}>
                    <div>
                      <span>{item.label}</span>
                      <strong>{item.value}</strong>
                    </div>
                    <div className="student-ability-track">
                      <span
                        style={{
                          width: `${Math.max(0, Math.min(100, item.value))}%`,
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </section>
            <section className="student-section">
              <h2 className="font-semibold mb-4">给下一轮的提醒</h2>
              {statusTips.map((tip, i) => (
                <p className="text-sm leading-7 mb-2" key={i}>
                  {i + 1}. {tip}
                </p>
              ))}
            </section>
            <details className="student-section">
              <summary className="cursor-pointer text-sm font-semibold">
                回忆与生成过程
              </summary>
              <RecalledMemoriesPanel
                memories={recalledMemories}
                className="mt-4"
              />
              <AgentReasoningPanel
                trace={reasoningTrace}
                engine={agentEngine}
                className="mt-4"
                live={loading}
              />
            </details>
          </aside>}
        </div>
      )}
    </div>
  );
}
