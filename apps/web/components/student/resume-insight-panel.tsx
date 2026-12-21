"use client";

import { useState } from "react";
import { analyzeStudentResume, extractStudentResumeFromFile, optimizeResumeWithAgent } from "@/lib/api/client";
import { ResumeAnalysis, ResumeOptimizeResult, ResumeSnapshot } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { PixelLinkMascot } from "@/components/agent/pixel-link-mascot";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Textarea } from "@/components/ui/textarea";
import { GlassCard } from "@/components/neo/glass-card";
import { cn } from "@/lib/utils";
import { useStudentSession } from "@/components/student/student-session-provider";

type ResumeTab = "input" | "analysis" | "optimize";

const tabs: { key: ResumeTab; label: string }[] = [
  { key: "input", label: "简历输入" },
  { key: "analysis", label: "匹配分析" },
  { key: "optimize", label: "AI 优化" },
];

export function ResumeInsightPanel({ snapshot, embedded = false }: { snapshot?: ResumeSnapshot; embedded?: boolean }) {
  const { studentId } = useStudentSession();
  const [resumeName, setResumeName] = useState(snapshot?.resumeName ?? "我的简历.pdf");
  const [targetJob, setTargetJob] = useState(snapshot?.targetJob ?? "产品运营专员");
  const [resumeText, setResumeText] = useState("");
  const [analysis, setAnalysis] = useState<ResumeAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState("待命");
  const [hint, setHint] = useState<string | null>(null);
  const [optimizeResult, setOptimizeResult] = useState<ResumeOptimizeResult | null>(null);
  const [liveTrace, setLiveTrace] = useState<string[]>([]);
  const [activeTab, setActiveTab] = useState<ResumeTab>("input");
  const [confirmedEdits, setConfirmedEdits] = useState<number[]>([]);
  const confirmedDraft = (() => {
    if (!optimizeResult) return "";
    const original = optimizeResult.optimizedResume;
    const edits = (optimizeResult.evidenceChanges ?? [])
      .map((change, index) => ({ ...change, index, start: original.indexOf(change.before) }))
      .filter(change => confirmedEdits.includes(change.index))
      .sort((a, b) => b.start - a.start);
    return edits.reduce((draft, change) => draft.slice(0, change.start) + change.after + draft.slice(change.start + change.before.length), original);
  })();

  const withProgress = async <T,>(stages: { label: string; ms: number }[], task: () => Promise<T>) => {
    setLoading(true);
    const total = stages.reduce((sum, s) => sum + s.ms, 0);
    const started = Date.now();
    setProgress(8);
    setStage(stages[0]?.label ?? "处理中");
    const timer = setInterval(() => {
      const elapsed = Date.now() - started;
      let index = 0;
      let remain = elapsed;
      for (const s of stages) {
        if (remain <= s.ms) break;
        remain -= s.ms;
        index += 1;
      }
      setStage(stages[Math.min(index, stages.length - 1)]?.label ?? "处理中");
      setProgress(Math.round(Math.max(8, Math.min(95, (elapsed / Math.max(700, total)) * 95))));
    }, 120);
    try {
      const result = await task();
      setProgress(100);
      setStage("完成");
      return result;
    } finally {
      clearInterval(timer);
      setLoading(false);
      setTimeout(() => setProgress(0), 900);
    }
  };

  const handleFile = async (file: File | null) => {
    if (!file) return;
    setResumeName(file.name);
    try {
      const extracted = await withProgress(
        [
          { label: "读取文件", ms: 450 },
          { label: "提取文本", ms: 1000 },
          { label: "回填内容", ms: 500 },
        ],
        () => extractStudentResumeFromFile({ studentId: studentId, file }),
      );
      setResumeText(extracted.extractedText);
      setHint(`已提取 ${extracted.charCount} 字（${extracted.fileType.toUpperCase()}）`);
    } catch {
      setHint("提取失败，请更换文件或手动粘贴。");
    }
  };

  const runOptimize = async () => {
    if (!resumeText.trim()) return;
    try {
      setLoading(true);
      setProgress(8);
      setStage("正在读取简历原文…");
      setLiveTrace([]);
      setOptimizeResult(null);
      setConfirmedEdits([]);
      setHint(null);

      const appendTrace = (line: string) => {
        setLiveTrace((prev) => [...prev, line]);
        setStage(line);
      };

      const result = await optimizeResumeWithAgent({
        studentId: studentId,
        originalResume: resumeText,
        targetJob,
        iterations: 3,
        scoreTarget: 85,
        stream: true,
        onTrace: appendTrace,
      });

      setOptimizeResult(result);
      setLiveTrace(result.reasoningTrace);
      setProgress(100);
      setStage("完成");
      setActiveTab("optimize");
      setHint("建议稿已生成。请核对每处原文依据，确认后再应用到编辑区。");
    } catch {
      setHint("简历优化 Agent 失败，请检查 API 与 OpenAI 配置。");
    } finally {
      setLoading(false);
      setTimeout(() => setProgress(0), 1200);
    }
  };

  const run = async () => {
    if (!resumeText.trim()) return;
    try {
      const result = await withProgress(
        [
          { label: "抽取简历结构", ms: 900 },
          { label: "匹配岗位关键词", ms: 1000 },
          { label: "生成 HR 评审", ms: 1100 },
        ],
        () =>
          analyzeStudentResume({
            studentId: studentId,
            resumeName,
            resumeText,
            targetJob,
          }),
      );
      setAnalysis(result);
      setActiveTab("analysis");
    } catch {
      setHint("解析失败，请稍后重试。");
    }
  };

  const content = (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-[14px] font-semibold text-white">简历分析看板</div>
        <div className="flex rounded-2xl border border-white/10 bg-slate-950/40 p-1">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key)}
              className={cn(
                "rounded-xl px-3 py-1.5 text-xs font-medium transition-all duration-200",
                activeTab === tab.key
                  ? "bg-cyan-500/20 text-cyan-100"
                  : "text-white/50 hover:bg-white/5 hover:text-white/75",
              )}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4 space-y-3">
        {activeTab === "input" ? (
          <>
            {snapshot ? (
              <div className="rounded-[16px] border border-white/10 bg-white/5 p-3 text-sm">
                <p className="font-medium text-white/90">最近一次分析</p>
                <p className="text-white/60">
                  {snapshot.resumeName} · {snapshot.targetJob} · 匹配分 {snapshot.fitScore}
                </p>
                <p className="text-white/60">{snapshot.fitSummary}</p>
              </div>
            ) : null}

            <Input
              className="border border-white/10 bg-white/5 text-white file:text-slate-700 placeholder:text-white/35 focus-visible:ring-cyan-300/30"
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={(e) => void handleFile(e.target.files?.[0] ?? null)}
            />
            <Input
              className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30"
              value={resumeName}
              onChange={(e) => setResumeName(e.target.value)}
              placeholder="简历文件名"
            />
            <Input
              className="border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30"
              value={targetJob}
              onChange={(e) => setTargetJob(e.target.value)}
              placeholder="目标岗位"
            />
            <Textarea
              className="min-h-[160px] border border-white/10 bg-white/5 text-white placeholder:text-white/35 focus-visible:ring-cyan-300/30"
              value={resumeText}
              onChange={(e) => setResumeText(e.target.value)}
              placeholder="粘贴简历内容，或先上传文件自动提取。"
            />
            {hint ? <p className="text-xs text-white/55">{hint}</p> : null}
            <div className="flex flex-wrap gap-2">
              <Button
                onClick={run}
                disabled={loading || !resumeText.trim()}
                variant="ghost" className="student-primary"
              >
                {loading ? "解析中..." : "生成匹配分析"}
              </Button>
              <Button
                onClick={() => {
                  setActiveTab("optimize");
                  void runOptimize();
                }}
                disabled={loading || !resumeText.trim()}
                variant="ghost" className="student-secondary"
              >
                {loading ? "优化中..." : "进入 AI 优化"}
              </Button>
            </div>
          </>
        ) : null}

        {activeTab === "analysis" ? (
          <>
            {!analysis ? (
              <div className="rounded-[16px] border border-dashed border-white/15 bg-white/[0.02] p-6 text-center text-sm text-white/50">
                请先在「简历输入」上传或粘贴简历，并生成匹配分析。
              </div>
            ) : (
              <div className="rounded-[16px] border border-white/10 bg-white/5 p-4 text-sm">
                <div className="mb-3 flex flex-wrap gap-2">
                  <Badge className="border border-emerald-300/20 bg-emerald-500/10 text-emerald-200">
                    匹配分 {analysis.analysis.fitScore}
                  </Badge>
                  <Badge className="border border-white/10 bg-white/5 text-white/70">{analysis.targetJob}</Badge>
                </div>
                <p className="leading-relaxed text-white/65">{analysis.analysis.fitSummary}</p>
                {analysis.analysis.highlights?.length ? (
                  <ul className="mt-4 space-y-1 text-white/55">
                    {analysis.analysis.highlights.map((s) => (
                      <li key={s}>亮点：{s}</li>
                    ))}
                  </ul>
                ) : null}
              </div>
            )}
            <Button
              variant="outline"
              className="border-white/10 bg-transparent text-white/70 hover:bg-white/5"
              onClick={() => setActiveTab("input")}
            >
              返回编辑简历
            </Button>
          </>
        ) : null}

        {activeTab === "optimize" ? (
          <>
            <div className="flex items-center gap-3 rounded-xl border border-[#80d9c7]/40 bg-[#183d4c] p-3 text-sm text-white">
              <PixelLinkMascot mood={loading ? "thinking" : "idle"} size={52} />
              <p><strong className="block">链仔陪你核对简历</strong><span className="text-white/70">先看原文依据，再决定采用哪一处修改。也可以点右下角告诉链仔你的目标。</span></p>
            </div>
            <div className="rounded-[16px] border border-white/10 bg-white/5 p-3 text-sm text-white/60">
              目标岗位：<span className="text-white/85">{targetJob || "未填写"}</span>
              {" · "}
              只根据简历原文提出建议，缺少的数据会请你补充。
            </div>

            <Button
              onClick={() => void runOptimize()}
              disabled={loading || !resumeText.trim()}
              variant="ghost" className="w-full student-primary"
            >
              {loading ? "正在核对原文与修改建议…" : "生成有依据的修改建议"}
            </Button>

            {(loading || progress > 0) && (
              <div className="rounded-[16px] border border-white/10 bg-white/5 p-3">
                <p className="text-xs text-white/55">{stage}</p>
                <Progress value={progress} className="mt-2 bg-white/10" />
              </div>
            )}

            {!!liveTrace.length && <p role="status" className="text-sm text-slate-500">{liveTrace[liveTrace.length - 1]}</p>}

            {optimizeResult && !loading ? (
              <div className="space-y-3">
                <div className="rounded-[16px] border border-cyan-400/20 bg-cyan-500/10 p-3 text-sm">
                  <p className="font-medium text-cyan-100">
                    逐处核对建议 · 已确认 {confirmedEdits.length} 处
                  </p>
                  <ul className="mt-2 space-y-1 text-white/65">
                    {optimizeResult.modificationLog.map((line) => <li key={line}>{line}</li>)}
                  </ul>
                </div>
                {(optimizeResult.evidenceChanges ?? []).map((change, index) => <article key={index} className="rounded-xl border border-slate-200 p-3 text-sm space-y-2">
                  <p><strong>原文：</strong>{change.before}</p><p><strong>建议：</strong>{change.after}</p><p>{change.reason}</p><p className="text-slate-500">核对说明：{change.review}</p>
                  <label className="flex min-h-11 items-center gap-2 cursor-pointer">
                    <input type="checkbox" checked={confirmedEdits.includes(index)} onChange={(event) => setConfirmedEdits(previous => event.target.checked ? [...previous, index] : previous.filter(value => value !== index))} />
                    确认采用第 {index + 1} 处修改
                  </label>
                </article>)}
                {!!optimizeResult.suggestedModifications.length && <div><h3>需要你补充或核对</h3><ul className="list-disc pl-5">{optimizeResult.suggestedModifications.map(item => <li key={item}>{item}</li>)}</ul></div>}
                <Textarea
                  readOnly
                  aria-label="已确认修改的简历预览"
                  className="min-h-[140px] border border-white/10 bg-white/5 text-white/80"
                  value={confirmedDraft}
                />
                <Button variant="ghost" className="student-primary" disabled={!confirmedEdits.length} onClick={() => {
                  if (resumeText.trim() !== optimizeResult.optimizedResume) { setHint("原文已发生变化，请重新生成建议，避免覆盖你的新编辑。"); return; }
                  setResumeText(confirmedDraft);
                  setOptimizeResult(null); setActiveTab("input"); setHint("已应用到本地编辑区，请再次核对后保存或投递。");
                }}>应用已确认的 {confirmedEdits.length} 处修改</Button>
              </div>
            ) : null}

            {hint ? <p className="text-xs text-white/55">{hint}</p> : null}
          </>
        ) : null}
      </div>
    </>
  );

  if (embedded) return <div className="px-1 py-1">{content}</div>;

  return <GlassCard className="px-6 py-5">{content}</GlassCard>;
}
