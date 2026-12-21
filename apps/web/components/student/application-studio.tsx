"use client";

import { PixelScene } from "./pixel-scene";
import { useEffect, useMemo, useState } from "react";
import {
  actSimulationEpisode,
  analyzeStudentResume,
  extractStudentResumeFromFile,
  startSimulationEpisode,
  submitStudentApplication,
  talkSimulationEpisode,
} from "@/lib/api/client";
import { AssessmentOutcome, ResumeAnalysis, SimulationEpisode, StudentApplication, TargetProfile } from "@/lib/types";
import { labelEpisodeStatus, labelTrend } from "@/lib/ui-labels";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";
import { GlassCard } from "@/components/neo/glass-card";
import { useStudentSession } from "@/components/student/student-session-provider";
import { SharedReport, SharedReportSummary, shareApi } from "@/components/simulator/report-sharing";

type SelectedJob = {
  jobId: string;
  jobTitle: string;
  company: string;
  companyId: string;
};

type ProgressMeta = {
  active: boolean;
  value: number;
  stage: string;
};

type StageItem = {
  label: string;
  durationMs: number;
};

const TOOL_OPTIONS = ["Excel", "SQL", "Python", "Figma", "Notion", "Tableau"] as const;

const PROFILE_FIELDS: { key: keyof TargetProfile; label: string; placeholder: string }[] = [
  { key: "targetRole", label: "目标角色", placeholder: "例如：产品运营专员" },
  { key: "businessFocus", label: "业务目标", placeholder: "例如：提升转化率、提升留存、缩短交付周期" },
  { key: "personalEdge", label: "个人优势证据", placeholder: "例如：项目成绩、工具能力、协作成果" },
  { key: "challengeBoundary", label: "挑战边界", placeholder: "例如：高压追问下表达不够结构化" },
  { key: "successSignal", label: "成功信号", placeholder: "例如：进入下一轮并获得岗位匹配正反馈" },
];

function inferAssessmentNeeds(jobText: string) {
  const text = jobText.toLowerCase();
  const codeNeed = /开发|工程|程序|前端|后端|算法|测试|技术|data engineer|software|developer|engineer|coding|python|java|cpp/.test(text);
  const toolNeed = /运营|分析|产品|增长|市场|项目|商分|数据|策划|投放|内容|operation|analyst|product|marketing|project/.test(text);
  return { codeNeed, toolNeed };
}

function inferToolSelection(jobText: string) {
  const text = jobText.toLowerCase();
  const picks: string[] = [];
  if (/数据|分析|analyst|data|sql/.test(text)) picks.push("SQL", "Excel", "Tableau");
  if (/产品|项目|product|project/.test(text)) picks.push("Notion", "Excel");
  if (/设计|原型|design|figma/.test(text)) picks.push("Figma");
  if (/开发|工程|python|developer|engineer/.test(text)) picks.push("Python");
  return Array.from(new Set(picks)).filter((item) => TOOL_OPTIONS.includes(item as (typeof TOOL_OPTIONS)[number]));
}

export function ApplicationStudio({
  initialItems,
  selectedJob,
  desktopDraft = false,
  savedResume,
}: {
  initialItems: StudentApplication[];
  selectedJob?: SelectedJob;
  desktopDraft?: boolean;
  savedResume?: { text: string; analysis: ResumeAnalysis };
}) {
  const { studentId } = useStudentSession();
  const [jobId, setJobId] = useState(selectedJob?.jobId ?? "");
  const [jobTitle, setJobTitle] = useState(selectedJob?.jobTitle ?? "");
  const [company, setCompany] = useState(selectedJob?.company ?? "");
  const [targetJob, setTargetJob] = useState(selectedJob?.jobTitle ?? "");

  const [resumeName, setResumeName] = useState(savedResume?.analysis.resumeName ?? "我的简历.pdf");
  const [resumeText, setResumeText] = useState(savedResume?.text ?? "");
  const [profile, setProfile] = useState<TargetProfile>({
    targetRole: selectedJob?.jobTitle ?? "",
    businessFocus: "",
    personalEdge: "",
    challengeBoundary: "",
    successSignal: "",
  });

  const [analysis, setAnalysis] = useState<ResumeAnalysis | null>(
    savedResume?.analysis.targetJob === selectedJob?.jobTitle ? savedResume?.analysis ?? null : null,
  );
  const [episode, setEpisode] = useState<SimulationEpisode | null>(null);
  const [answerInput, setAnswerInput] = useState("");
  const [talkInput, setTalkInput] = useState("");
  const [outcome, setOutcome] = useState<AssessmentOutcome | null>(null);
  const [applications, setApplications] = useState<StudentApplication[]>(initialItems);
  const [trainingShares, setTrainingShares] = useState<SharedReport[]>([]);
  const [trainingShareId, setTrainingShareId] = useState("");
  const [shareError, setShareError] = useState("");
  useEffect(() => {
    let active = true;
    shareApi<{ items: SharedReport[] }>("/shares").then(result => {
      if (active) setTrainingShares(result.items.filter(item =>
        item.status === "active" && item.recipient_kind === "enterprise"
        && (!desktopDraft || item.recipient_id === selectedJob?.companyId),
      ));
    }).catch(() => {
      if (active) setShareError("暂时无法读取报告授权，可以先继续准备投递。");
    });
    return () => { active = false; };
  }, [desktopDraft, selectedJob?.companyId]);
  const [error, setError] = useState<string | null>(null);
  const [hint, setHint] = useState<string | null>(null);
  const [progress, setProgress] = useState<ProgressMeta>({ active: false, value: 0, stage: "待命" });

  const [codeNeed, setCodeNeed] = useState(false);
  const [toolNeed, setToolNeed] = useState(false);
  const [codeSnippet, setCodeSnippet] = useState("");
  const [toolSelection, setToolSelection] = useState<string[]>([]);
  const [toolMethod, setToolMethod] = useState("");

  const latestTurn = useMemo(() => (episode?.turns.length ? episode.turns[episode.turns.length - 1] : null), [episode]);
  const canApply = Boolean(analysis && jobId.trim() && jobTitle.trim() && company.trim() && resumeText.trim());

  const applyAutoAssessmentRule = (sourceText: string) => {
    const inferred = inferAssessmentNeeds(sourceText);
    const inferredTools = inferToolSelection(sourceText);
    setCodeNeed(inferred.codeNeed);
    setToolNeed(inferred.toolNeed);
    setToolSelection(inferred.toolNeed ? inferredTools : []);
    if (!inferred.toolNeed) setToolMethod("");
    if (!inferred.codeNeed) setCodeSnippet("");
  };

  useEffect(() => {
    const source = `${jobTitle} ${targetJob}`;
    applyAutoAssessmentRule(source);
    // only auto-apply when selected job changes or first render
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedJob?.jobId]);

  const completionRate = useMemo(() => {
    const chunks = [
      Number(Boolean(resumeText.trim())),
      Number(Boolean(analysis)),
      Number(Boolean(episode)),
      Number(Boolean(outcome)),
      Number(Boolean(jobTitle.trim() && company.trim())),
      Number(Boolean(!codeNeed || codeSnippet.trim())),
      Number(Boolean(!toolNeed || (toolSelection.length && toolMethod.trim()))),
    ];
    return Math.round((chunks.reduce((sum, n) => sum + n, 0) / chunks.length) * 100);
  }, [resumeText, analysis, episode, outcome, jobTitle, company, codeNeed, codeSnippet, toolNeed, toolSelection, toolMethod]);

  const withProgress = async <T,>(stages: StageItem[], task: () => Promise<T>) => {
    setError(null);
    setHint(null);
    const total = stages.reduce((sum, item) => sum + item.durationMs, 0);
    const started = Date.now();
    setProgress({ active: true, value: 6, stage: stages[0]?.label ?? "处理中" });
    const timer = setInterval(() => {
      const elapsed = Date.now() - started;
      let cursor = 0;
      let remain = elapsed;
      for (const stage of stages) {
        if (remain <= stage.durationMs) break;
        remain -= stage.durationMs;
        cursor += 1;
      }
      const ratio = Math.min(0.95, elapsed / Math.max(700, total));
      setProgress({
        active: true,
        value: Math.round(Math.max(6, ratio * 95)),
        stage: stages[Math.min(cursor, stages.length - 1)]?.label ?? "处理中",
      });
    }, 120);
    try {
      const result = await task();
      setProgress({ active: true, value: 100, stage: "完成" });
      return result;
    } finally {
      clearInterval(timer);
      setTimeout(() => setProgress({ active: false, value: 0, stage: "待命" }), 900);
    }
  };

  const handleUpload = async (file: File | null) => {
    if (!file) return;
    try {
      const extracted = await withProgress(
        [
          { label: "读取简历文件", durationMs: 500 },
          { label: "提取可读文本", durationMs: 1000 },
          { label: "回填简历内容", durationMs: 500 },
        ],
        () => extractStudentResumeFromFile({ studentId: studentId, file }),
      );
      setResumeName(extracted.resumeName);
      setResumeText(extracted.extractedText);
      setAnalysis(null);
      setHint(`已提取 ${extracted.charCount} 字（${extracted.fileType.toUpperCase()}）`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "文件提取失败");
    }
  };

  const handleCodeUpload = async (file: File | null) => {
    if (!file) return;
    try {
      const text = await file.text();
      setCodeSnippet(text.slice(0, 6000));
      setHint(`已读取代码片段：${file.name}`);
    } catch {
      setError("代码文件读取失败");
    }
  };

  const startResumeAnalysis = async () => {
    if (!resumeText.trim()) {
      setHint("请先上传简历文件（PDF/DOCX/TXT）或粘贴简历文本。");
      return;
    }
    if (!targetJob.trim()) {
      setHint("请填写目标岗位，再分析简历。");
      return;
    }
    try {
      const result = await withProgress(
        [
          { label: "解析简历结构", durationMs: 900 },
          { label: "匹配岗位关键词", durationMs: 1000 },
          { label: "生成 HR 建议", durationMs: 1100 },
        ],
        () => analyzeStudentResume({ studentId: studentId, resumeName, resumeText, targetJob }),
      );
      setAnalysis(result);
    } catch (e) {
      setError(e instanceof Error ? e.message : "简历解析失败");
    }
  };

  const startAssessment = async () => {
    if (!analysis) {
      setHint("请先完成简历 AI 解析，再启动测评剧情。");
      return;
    }
    if (codeNeed && !codeSnippet.trim()) {
      setHint("该岗位要求代码能力，请先上传或粘贴代码片段。");
      return;
    }
    if (toolNeed && (!toolSelection.length || !toolMethod.trim())) {
      setHint("该岗位要求工具能力，请先选择工具并填写方法说明。");
      return;
    }

    const objective = [
      `是否要求代码能力：${codeNeed ? "是" : "否"}`,
      codeNeed ? `代码样本：${codeSnippet.length} 字` : "代码样本：无",
      `是否要求工具能力：${toolNeed ? "是" : "否"}`,
      toolNeed ? `工具清单：${toolSelection.join("、")}` : "工具清单：无",
      toolNeed ? `工具方法：${toolMethod}` : "工具方法：无",
    ].join("；");

    const target = [
      `目标岗位：${targetJob}`,
      `岗位ID：${jobId}`,
      `企业：${company}`,
      `目标角色：${profile.targetRole}`,
      `业务目标：${profile.businessFocus}`,
      `优势证据：${profile.personalEdge}`,
      `挑战边界：${profile.challengeBoundary}`,
      `成功信号：${profile.successSignal}`,
      `客观能力考察：${objective}`,
    ]
      .filter(Boolean)
      .join("；");

    try {
      const created = await withProgress(
        [
          { label: "构建岗位定制剧情", durationMs: 900 },
          { label: "生成角色发问", durationMs: 1200 },
          { label: "初始化评分看板", durationMs: 800 },
        ],
        () => startSimulationEpisode({ studentId: studentId, simulationType: "job", target }),
      );
      setEpisode(created);
      setAnswerInput("");
      setTalkInput("");
      setOutcome(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "启动测评失败");
    }
  };

  const buildOutcome = (ep: SimulationEpisode): AssessmentOutcome => ({
    assessmentId: ep.episodeId,
    overallScore: null,
    summary: "剧情练习已结束。代码长度和工具勾选不能证明能力；独立表现请在能力训练室完成任务后查看。",
    dimensions: [],
    recommendations: ["在能力训练室完成一次带原文依据的训练。"],
    createdAt: new Date().toISOString(),
  });

  const submitTurn = async () => {
    if (!episode || !answerInput.trim()) return;
    try {
      const next = await withProgress(
        [
          { label: "解析回答", durationMs: 900 },
          { label: "生成剧情反馈", durationMs: 1200 },
          { label: "刷新下一问", durationMs: 900 },
        ],
        () => actSimulationEpisode(episode.episodeId, answerInput.trim()),
      );
      setEpisode(next.episode);
      setAnswerInput("");
      if (next.finished) {
        setOutcome(buildOutcome(next.episode));
        setHint("剧情练习已结束，反馈仅供复盘。");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "提交回合失败");
    }
  };

  const askRole = async () => {
    if (!episode || !talkInput.trim()) return;
    try {
      const response = await withProgress(
        [
          { label: "理解追问语义", durationMs: 700 },
          { label: "角色组织回复", durationMs: 900 },
          { label: "同步上下文", durationMs: 500 },
        ],
        () => talkSimulationEpisode(episode.episodeId, talkInput.trim()),
      );
      setEpisode({ ...episode, dialogue: response.dialogue });
      setTalkInput("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "追问失败");
    }
  };

  const submitBundle = async () => {
    if (!analysis) {
      setHint("请先完成简历解析。");
      return;
    }
    if (!canApply) {
      setHint("请检查岗位信息、企业名称和简历内容是否完整。");
      return;
    }
    const profileEnhanced: TargetProfile = {
      ...profile,
      personalEdge: `${profile.personalEdge}；客观考察：${codeNeed ? "代码" : "无代码"} / ${toolNeed ? `工具(${toolSelection.join("、")})` : "无工具"}`,
    };
    try {
      const result = await withProgress(
        [
          { label: "封装投递包", durationMs: 700 },
          { label: "同步解析与评估", durationMs: 1100 },
          { label: "推送企业端", durationMs: 900 },
        ],
        () =>
          submitStudentApplication({
            trainingShareId,
            studentId: studentId,
            jobId,
            jobTitle,
            company,
            resumeName,
            resumeText,
            targetJob,
            targetProfile: profileEnhanced,
            resumeAnalysis: analysis,
            assessmentResult: outcome ?? { assessmentId: "unassessed", overallScore: null, summary: "未附旧版测评", dimensions: [], recommendations: [], createdAt: new Date().toISOString() },
          }),
      );
      setApplications((prev) => [result.application, ...prev]);
      setHint("投递成功，企业端已可查看完整材料。");
    } catch (e) {
      setError(e instanceof Error ? e.message : "投递失败");
    }
  };

  return (
    <div className="student-application-studio space-y-5">
      <GlassCard className="overflow-hidden px-5 py-5 md:px-6">
        <h2 className="font-display text-xl font-semibold tracking-tight text-white md:text-2xl">投递准备进度</h2>
        <p className="mt-1 text-sm text-white/65">上传简历 → AI 解析 → 岗位定制测评 → 确认并投递</p>
        <nav aria-label="投递准备步骤" className="student-step-nav">{["岗位目标", "简历解析", "能力材料", "情境测评", "确认投递"].map((label, i) => <a key={label} href={`#application-step-${i + 1}`}>{i + 1}. {label}</a>)}</nav>
        <div className="mt-4 space-y-3">
          <div className="space-y-4">
            <div className="space-y-2">
              <p className="text-sm leading-6 text-white/70">从岗位信息开始，完成每一步后会自动更新整体进度。</p>
              {selectedJob ? (
                <div className="rounded-[16px] border border-cyan-300/15 bg-cyan-300/[0.06] p-3 text-sm text-white/75">
                  已选岗位：{selectedJob.jobTitle} / {selectedJob.company}
                </div>
              ) : null}
            </div>
          </div>
          <div className="rounded-[16px] border border-white/10 bg-white/5 p-3">
            <div className="mb-2 flex items-center justify-between text-xs text-white/55">
              <span>流程完成度</span>
              <span>{completionRate}%</span>
            </div>
            <Progress value={completionRate} className="bg-white/10" />
          </div>
          {progress.active ? (
            <div className="rounded-[16px] border border-white/10 bg-white/5 p-3">
              <p className="text-xs text-white/55">{progress.stage}</p>
              <Progress value={progress.value} className="mt-2 bg-white/10" />
            </div>
          ) : null}
        </div>
      </GlassCard>

      <GlassCard className="px-6 py-5">
        <h2 id="application-step-1" className="font-display text-lg font-semibold text-white">1. 岗位与目标</h2>
        <div className="mt-4 space-y-3">
          <label htmlFor="application-job-id" className="text-sm text-white/65">岗位 ID</label>
          <Input id="application-job-id" name="jobId" className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30" value={jobId} readOnly={desktopDraft} onChange={(e) => setJobId(e.target.value)} placeholder="岗位 ID" />
          <label htmlFor="application-job-title" className="text-sm text-white/65">岗位名称</label>
          <Input id="application-job-title" name="jobTitle" className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30" value={jobTitle} readOnly={desktopDraft} onChange={(e) => setJobTitle(e.target.value)} placeholder="岗位名称" />
          <label htmlFor="application-company" className="text-sm text-white/65">企业名称</label>
          <Input id="application-company" name="company" className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30" value={company} readOnly={desktopDraft} onChange={(e) => setCompany(e.target.value)} placeholder="企业名称" />
          <label htmlFor="application-target" className="text-sm text-white/65">测评目标岗位</label>
          <Input id="application-target" name="targetJob" className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30" value={targetJob} disabled={progress.active} onChange={(e) => { setTargetJob(e.target.value); setAnalysis(null); }} placeholder="目标岗位（用于岗位定制测评）" />
          <div className="flex flex-wrap items-center gap-2 rounded-[16px] border border-white/10 bg-white/5 p-3">
            <p className="text-xs text-white/55">岗位要求自动识别：</p>
            <Badge className={codeNeed ? "border border-cyan-300/20 bg-cyan-500/10 text-cyan-200" : "border border-white/10 bg-white/5 text-white/60"}>{codeNeed ? "代码能力：需要" : "代码能力：可选"}</Badge>
            <Badge className={toolNeed ? "border border-cyan-300/20 bg-cyan-500/10 text-cyan-200" : "border border-white/10 bg-white/5 text-white/60"}>{toolNeed ? "工具能力：需要" : "工具能力：可选"}</Badge>
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="ml-auto border-white/10 bg-white/5 text-white/80 hover:bg-white/10 hover:text-white"
              onClick={() => {
                applyAutoAssessmentRule(`${jobTitle} ${targetJob}`);
                setHint("已按当前岗位重新识别考察项。");
              }}
            >
              重新识别
            </Button>
          </div>
          {PROFILE_FIELDS.map((field) => (
            <div key={field.key} className="space-y-1">
              <label htmlFor={`profile-${field.key}`} className="text-sm text-white/65">{field.label}</label>
              <Textarea
                id={`profile-${field.key}`}
                name={field.key}
                className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30"
                value={profile[field.key]}
                onChange={(e) => setProfile((prev) => ({ ...prev, [field.key]: e.target.value }))}
                placeholder={field.placeholder}
              />
            </div>
          ))}
        </div>
      </GlassCard>

      <GlassCard className="px-6 py-5">
        <h2 id="application-step-2" className="font-display text-lg font-semibold text-white">2. 简历上传与解析</h2>
        <div className="mt-4 space-y-3">
          <label htmlFor="resume-file" className="text-sm text-white/65">上传简历文件</label>
          <Input id="resume-file" name="resumeFile" className="border border-white/10 bg-white/5 text-white file:text-white/80 placeholder:text-white/35 focus-visible:ring-cyan-300/30" type="file" accept=".pdf,.docx,.txt" disabled={progress.active} onChange={(e) => void handleUpload(e.target.files?.[0] ?? null)} />
          <label htmlFor="resume-name" className="text-sm text-white/65">简历名称</label>
          <Input id="resume-name" name="resumeName" className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30" value={resumeName} disabled={progress.active} onChange={(e) => { setResumeName(e.target.value); setAnalysis(null); }} placeholder="简历文件名" />
          <label htmlFor="resume-content" className="text-sm text-white/65">简历内容</label>
          <Textarea id="resume-content" name="resumeText" className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30" value={resumeText} disabled={progress.active} onChange={(e) => { setResumeText(e.target.value); setAnalysis(null); }} placeholder="粘贴简历内容，或先上传文件自动提取。" />
          <Button onClick={startResumeAnalysis} disabled={progress.active || !resumeText.trim()} className="bg-cyan-500/20 text-cyan-100 hover:bg-cyan-500/25">
            生成 AI 简历解析
          </Button>
          {analysis ? (
            <div className="space-y-3 rounded-[16px] border border-white/10 bg-white/5 p-3">
              <div className="flex flex-wrap gap-2">
                <Badge className="border border-emerald-300/20 bg-emerald-500/10 text-emerald-200">匹配分 {analysis.analysis.fitScore}</Badge>
                <Badge className="border border-white/10 bg-white/5 text-white/70">{analysis.targetJob}</Badge>
                <Badge className="border border-white/10 bg-white/5 text-white/70">{analysis.extracted.candidateName}</Badge>
              </div>
              <p className="text-sm text-white/60">{analysis.analysis.fitSummary}</p>
            </div>
          ) : null}
        </div>
      </GlassCard>

      <GlassCard className="px-6 py-5">
        <h2 id="application-step-3" className="font-display text-lg font-semibold text-white">3. 补充岗位所需能力</h2>
        <div className="mt-4 space-y-3">
          {codeNeed ? (
            <div className="space-y-2 rounded-[16px] border border-white/10 bg-white/5 p-3">
              <p className="text-sm font-medium text-white/85">代码能力样本</p>
              <Input
                className="border border-white/10 bg-white/5 text-white file:text-white/80 placeholder:text-white/35 focus-visible:ring-cyan-300/30"
                type="file"
                accept=".js,.ts,.py,.java,.cpp,.txt,.md"
                onChange={(e) => void handleCodeUpload(e.target.files?.[0] ?? null)}
              />
              <Textarea
                className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30"
                value={codeSnippet}
                onChange={(e) => setCodeSnippet(e.target.value)}
                placeholder="粘贴关键代码片段，供 AI 分析结构、复杂度与质量。"
              />
            </div>
          ) : (
            <p className="text-sm text-white/55">当前岗位未识别出强制代码能力要求。</p>
          )}

          {toolNeed ? (
            <div className="space-y-2 rounded-[16px] border border-white/10 bg-white/5 p-3">
              <p className="text-sm font-medium text-white/85">工具能力考察</p>
              <div className="flex flex-wrap gap-2">
                {TOOL_OPTIONS.map((tool) => (
                  <Button
                    key={tool}
                    type="button"
                    size="sm"
                    variant={toolSelection.includes(tool) ? "default" : "outline"}
                    className={
                      toolSelection.includes(tool)
                        ? "bg-cyan-500/20 text-cyan-100 hover:bg-cyan-500/25"
                        : "border-white/10 bg-white/5 text-white/75 hover:bg-white/10 hover:text-white"
                    }
                    onClick={() =>
                      setToolSelection((prev) => (prev.includes(tool) ? prev.filter((v) => v !== tool) : [...prev, tool]))
                    }
                  >
                    {tool}
                  </Button>
                ))}
              </div>
              <Textarea
                className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30"
                value={toolMethod}
                onChange={(e) => setToolMethod(e.target.value)}
                placeholder="描述你如何用这些工具解决岗位相关问题。"
              />
            </div>
          ) : (
            <p className="text-sm text-white/55">当前岗位未识别出强制工具能力要求。</p>
          )}
        </div>
      </GlassCard>

      <GlassCard className="px-6 py-5">
        <h2 id="application-step-4" className="font-display text-lg font-semibold text-white">4. 完成岗位定制测评</h2>
        <div className="mt-4 space-y-3">
          <Button
            variant="outline"
            className="border-white/10 bg-white/5 text-white/80 hover:bg-white/10 hover:text-white"
            onClick={startAssessment}
            disabled={progress.active}
          >
            启动岗位定制测评
          </Button>

          {episode ? (
            <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
              <div className="space-y-3 rounded-[16px] border border-white/10 bg-white/5 p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className="border border-white/10 bg-white/10 text-white">
                    阶段 {episode.currentStage}/{episode.totalStages}
                  </Badge>
                  <Badge className="border border-white/10 bg-white/5 text-white/70">{labelEpisodeStatus(episode.status)}</Badge>
                  {episode.currentEvent ? <Badge className="border border-white/10 bg-white/5 text-white/70">{episode.currentEvent.npcRole}</Badge> : null}
                </div>
                <Progress value={(episode.currentStage / episode.totalStages) * 100} className="bg-white/10" />
                {episode.currentEvent ? (
                  <div className="rounded-[16px] border border-white/10 bg-white/5 p-3">
                    <p className="font-medium text-white">角色发问：{episode.currentEvent.title}</p>
                    <p className="mt-1 text-sm text-white/60">{episode.currentEvent.description}</p>
                    <p className="mt-2 rounded-[12px] border border-white/10 bg-white/5 p-2 text-sm text-white/70">
                      {episode.currentEvent.openingLine}
                    </p>
                  </div>
                ) : null}

                <div className="space-y-2">
                  <PixelScene compact npcName={episode.currentEvent?.npcRole || "面试官"} playerAction={progress.active ? "thinking" : episode.status === "completed" ? "celebrate" : answerInput || talkInput ? "typing" : "listening"} npcAction={progress.active ? "thinking" : episode.status === "completed" ? "celebrate" : answerInput || talkInput ? "listening" : "speaking"} message="先了解情境，再用你的经历给出答案。" />
                  <div className="flex gap-3">
                    <div className="w-full">
                      <div className="max-h-64 space-y-2 overflow-y-auto rounded-[16px] border border-white/10 bg-white/5 p-2">
                        {episode.dialogue.map((msg, idx) => (
                          <div key={`${msg.timestamp}-${idx}`} className={msg.speaker === "user" ? "text-right" : "text-left"}>
                            <div
                              className={
                                msg.speaker === "user"
                                  ? "ml-auto inline-block max-w-[88%] rounded-lg border border-cyan-300/20 bg-cyan-500/15 px-3 py-2 text-sm text-white"
                                  : "inline-block max-w-[88%] rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-sm text-white/80"
                              }
                            >
                              {msg.content}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>

                  </div>
                </div>

                {episode.status !== "completed" ? (
                  <>
                    <div className="space-y-2 rounded-[16px] border border-white/10 bg-white/5 p-3">
                      <p className="text-sm font-medium text-white/85">本回合作答</p>
                      {episode.currentEvent?.choices?.length ? <div className="student-choice-grid">{episode.currentEvent.choices.map((choice, i) => <button type="button" className="student-choice" key={i} disabled={progress.active} onClick={() => setAnswerInput(choice)}><span className="student-choice-index">{String.fromCharCode(65 + i)}</span>{choice}<span className="block text-xs mt-1">使用这个思路，可继续补充</span></button>)}</div> : null}
                      <div className="flex items-start gap-3">

                        <div className="w-full">
                          <Textarea
                            className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30"
                            value={answerInput}
                            onChange={(e) => setAnswerInput(e.target.value)}
                            aria-label="本回合回答"
                            disabled={progress.active}
                            placeholder="直接输入你的回答。"
                          />
                          <div className="mt-2 flex justify-end">
                            <Button onClick={submitTurn} disabled={progress.active || !answerInput.trim()} className="bg-cyan-500/20 text-cyan-100 hover:bg-cyan-500/25">
                              提交并推进剧情
                            </Button>
                          </div>
                        </div>
                      </div>
                    </div>
                    <div className="space-y-2 rounded-[16px] border border-white/10 bg-white/5 p-3">
                      <p className="text-sm font-medium text-white/85">追问角色（可选）</p>
                      <div className="flex gap-2">
                        <Input
                          className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30"
                          value={talkInput}
                          onChange={(e) => setTalkInput(e.target.value)}
                          aria-label="向角色追问"
                          disabled={progress.active}
                          placeholder="向角色追问..."
                        />
                        <Button
                          variant="outline"
                          className="border-white/10 bg-white/5 text-white/80 hover:bg-white/10 hover:text-white"
                          onClick={askRole}
                          disabled={progress.active || !talkInput.trim()}
                        >
                          追问
                        </Button>
                      </div>
                    </div>
                  </>
                ) : null}
              </div>

              <div className="space-y-3 rounded-[16px] border border-white/10 bg-white/5 p-3">
                <p className="text-sm font-medium text-white/85">实时能力评分</p>
                {latestTurn ? (
                  latestTurn.aggregate.abilityScores.map((item) => (
                    <div key={item.key} className="space-y-1">
                      <div className="flex items-center justify-between text-xs text-white/55">
                        <span>{item.label}</span>
                        <span>
                          {item.score}/100 · {labelTrend(item.trend)}
                        </span>
                      </div>
                      <Progress value={item.score} className="bg-white/10" />
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-white/55">这里展示旧版剧情反馈，不作为独立能力等级。</p>
                )}
              </div>
            </div>
          ) : null}

          {outcome ? (
            <div className="space-y-2 rounded-[16px] border border-white/10 bg-white/5 p-3 text-sm">
              <p className="font-medium text-white">练习反馈：{outcome.overallScore == null ? "尚无独立能力评估" : "旧版参考记录"}</p>
              <p className="text-white/60">{outcome.summary}</p>
            </div>
          ) : null}
        </div>
      </GlassCard>

      <GlassCard className="px-6 py-5">
        <h2 id="application-step-5" className="font-display text-lg font-semibold text-white">5. 确认并投递</h2>
        <div className="mt-4 space-y-3">
          <p className="text-sm text-white/60">提交后同步简历与岗位匹配分析。可选附加已确认授权给本企业的训练摘要，原始训练材料不发送。</p>
          <label className="block text-sm">附加训练报告（选填）<select className="mt-2 block w-full" value={trainingShareId} onChange={event => setTrainingShareId(event.target.value)}><option value="">不附加报告</option>{trainingShares.map(share => <option key={share.id} value={share.id}>{share.recipient_name} · {share.summary?.title} · 第 {share.summary?.version} 版</option>)}</select></label>
          {trainingShareId && trainingShares.find(share => share.id === trainingShareId) && <SharedReportSummary share={trainingShares.find(share => share.id === trainingShareId)!} />}
          {shareError && <p>{shareError}</p>}
          <a className="student-inline-link" href="/student/simulators/lab">在能力训练室预览报告并管理授权</a>
          <Button onClick={submitBundle} disabled={progress.active || !canApply} className="bg-emerald-500/15 text-emerald-100 hover:bg-emerald-500/20">
            确认材料并投递
          </Button>
          {hint ? <p role="status" className="text-sm text-white/65">{hint}</p> : null}
          {error ? <p role="alert" className="rounded-xl border border-rose-400/20 bg-rose-400/10 px-3 py-2 text-sm text-rose-100">{error}</p> : null}
        </div>
      </GlassCard>

      <GlassCard className="px-6 py-5">
        <h2 className="font-display text-lg font-semibold text-white">投递记录（{applications.length}）</h2>
        <div className="mt-4 rounded-[18px] border border-white/10 bg-white/5 p-2">
          <Table className="text-white/80">
            <TableHeader className="[&_tr]:border-white/10">
              <TableRow className="border-white/10 hover:bg-transparent">
                <TableHead className="text-white/50">申请编号</TableHead>
                <TableHead className="text-white/50">岗位</TableHead>
                <TableHead className="text-white/50">企业</TableHead>
                <TableHead className="text-white/50">状态</TableHead>
                <TableHead className="text-white/50">简历匹配</TableHead>
                <TableHead className="text-white/50">测评得分</TableHead>
                <TableHead className="text-white/50">日期</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {applications.length === 0 ? (
                <TableRow className="border-white/10 hover:bg-transparent">
                  <TableCell colSpan={7} className="py-10 text-center text-sm text-white/55">
                    还没有投递记录。完成上方步骤并确认投递后，记录会显示在这里。
                  </TableCell>
                </TableRow>
              ) : applications.map((row) => (
                <TableRow key={`${row.id}-${row.date}`} className="border-white/10 hover:bg-white/5">
                  <TableCell className="text-white/80">{row.id}</TableCell>
                  <TableCell className="text-white/80">{row.job}</TableCell>
                  <TableCell className="text-white/80">{row.company}</TableCell>
                  <TableCell>
                    <Badge className="border border-white/10 bg-white/5 text-white/70">{row.status}</Badge>
                  </TableCell>
                  <TableCell className="text-white/80">{row.resumeFitScore ?? "-"}</TableCell>
                  <TableCell className="text-white/80">{row.assessmentScore ?? "-"}</TableCell>
                  <TableCell className="text-white/80">{row.date}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </GlassCard>
    </div>
  );
}
