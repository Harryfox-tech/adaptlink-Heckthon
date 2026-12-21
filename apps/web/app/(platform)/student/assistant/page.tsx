"use client";

import Link from "next/link";
import { StudentPageHeader } from "@/components/student/student-page-header";
import { FormEvent } from "react";
import { useChat } from "ai/react";
import { Bot, MessageSquare, Send, Sparkles, UserRound } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import { labelChatStatus } from "@/lib/ui-labels";

const prompts = [
  "根据我的实际训练记录，我下一步最该练什么？",
  "帮我准备数据分析实习生一面的回答框架。",
  "用招聘方视角指出我的简历还缺少哪些证据。",
];

export default function StudentAssistantPage() {
  const { messages, input, handleInputChange, handleSubmit, status, error, setInput } = useChat({
    api: "/api/chat",
    initialInput: "看看我的训练记录，解释哪些表现已经有依据，哪些需要独立复测。",
  });

  const submit = (event: FormEvent<HTMLFormElement>) => {
    if (!input.trim()) {
      event.preventDefault();
      return;
    }
    handleSubmit(event);
  };

  const isStreaming = status === "streaming" || status === "submitted";

  return (
    <div className="space-y-5">
      <StudentPageHeader title="下一步，我们一起想" description="围绕简历、面试和目标岗位获得具体建议。描述你的困惑，把大目标拆成可执行的小步骤。" image="assistant" />

      <Card className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 px-4 py-3 md:px-5">
          <div className="flex items-center gap-2 text-sm font-medium text-white">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-cyan-300/10 text-cyan-200">
              <Bot className="h-4 w-4" aria-hidden />
            </span>
            职业顾问
          </div>
          <Badge variant="outline" aria-live="polite">{labelChatStatus(status)}</Badge>
        </div>

        <div className="min-h-[420px] max-h-[58vh] space-y-5 overflow-y-auto px-4 py-6 md:px-6" aria-live="polite">
          {messages.length === 0 ? (
            <div className="mx-auto flex max-w-xl flex-col items-center justify-center py-10 text-center">
              <span className="flex h-12 w-12 items-center justify-center rounded-2xl border border-white/10 bg-white/5 text-cyan-200">
                <MessageSquare className="h-5 w-5" aria-hidden />
              </span>
              <h2 className="mt-4 font-display text-xl font-semibold text-white">从一个具体问题开始</h2>
              <p className="mt-2 text-sm leading-relaxed text-white/65">描述目标岗位、当前困难或希望改善的材料，助手会把建议拆成可执行步骤。</p>
            </div>
          ) : (
            messages.map((message) => {
              const fromUser = message.role === "user";
              const evidenceIndex = message.parts?.findIndex(part => part.type === "tool-invocation" && part.toolInvocation.toolName === "readTrainingEvidence") ?? -1;
              const reply = !fromUser && evidenceIndex >= 0
                ? message.parts!.slice(evidenceIndex + 1).filter(part => part.type === "text").map(part => part.text).join("\n\n")
                : message.content;
              const paragraphs = reply.split(/\n\s*\n/);
              const brief = paragraphs.slice(0, 2).join("\n\n");
              const more = paragraphs.slice(2).join("\n\n");
              return (
                <article key={message.id} className={`flex gap-3 ${fromUser ? "flex-row-reverse" : ""}`}>
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-white/10 bg-white/5 text-white/70">
                    {fromUser ? <UserRound className="h-4 w-4" aria-hidden /> : <Bot className="h-4 w-4" aria-hidden />}
                  </span>
                  <div className={`min-w-0 max-w-[85%] whitespace-pre-wrap break-words rounded-2xl px-4 py-3 text-sm leading-6 ${fromUser ? "bg-cyan-300 text-[#082932]" : "border border-white/10 bg-white/5 text-white/85"}`}>
                    {fromUser ? reply : brief}
                    {!fromUser && more && <details className="mt-2"><summary>展开其余建议</summary><p>{more}</p></details>}
                    {message.toolInvocations?.map(invocation => {
                      if (invocation.state !== "result") return <p key={invocation.toolCallId} role="status">正在查阅训练依据…</p>;
                      const result = invocation.result;
                      if (invocation.toolName === "preparePractice" && typeof result?.url === "string" && result.url.startsWith("/student/simulators/lab?")) return <Link key={invocation.toolCallId} className="student-primary mt-3" href={result.url}>查看练习草稿：{result.title}</Link>;
                      if (invocation.toolName === "readTrainingEvidence") return <div key={invocation.toolCallId} className="mt-3 border-t border-slate-200 pt-3 text-sm">
                        <p>{result?.available ? "已读取你有权限查看的有效训练记录" : "暂时无法读取训练记录"}</p>
                        {result?.available && (result.reports ?? []).slice(0, 3).map((report: { report_id: string; title: string; url: string }) => report.url.startsWith("/student/simulators/lab?") ? <Link className="student-text-link mt-2 block" key={report.report_id} href={report.url}>依据：{report.title}</Link> : null)}
                      </div>;
                      return null;
                    })}
                  </div>
                </article>
              );
            })
          )}
        </div>

        <div className="border-t border-white/10 bg-black/10 p-4 md:p-5">
          <div className="mb-3 flex gap-2 overflow-x-auto pb-1" aria-label="推荐问题">
            {prompts.map((prompt) => (
              <button
                key={prompt}
                type="button"
                onClick={() => setInput(prompt)}
                className="shrink-0 rounded-full border border-white/10 bg-white/5 px-3 py-2 text-xs text-white/70 transition-colors hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-200"
              >
                {prompt}
              </button>
            ))}
          </div>
          <form onSubmit={submit} className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <label htmlFor="assistant-prompt" className="sr-only">向求职助手提问</label>
            <Textarea
              id="assistant-prompt"
              name="prompt"
              value={input}
              onChange={handleInputChange}
              placeholder="例如：请帮我准备数据分析实习生一面的高频问题和回答框架。"
              className="min-h-[104px] flex-1 resize-y"
            />
            <Button type="submit" disabled={isStreaming || !input.trim()} className="sm:mb-0.5">
              {isStreaming ? "生成中…" : <>发送 <Send className="h-4 w-4" aria-hidden /></>}
            </Button>
          </form>
          {error ? (
            <p role="alert" className="mt-3 rounded-xl border border-rose-400/20 bg-rose-400/10 px-3 py-2 text-sm text-rose-100">
              暂时无法生成回答，请检查网络后重新发送。
            </p>
          ) : null}
          <p className="mt-3 text-xs leading-relaxed text-white/50">AI 建议可能存在偏差，投递前请核对公司与岗位信息。</p>
        </div>
      </Card>
    </div>
  );
}
