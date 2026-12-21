"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { deleteLifeMemory, getLifeMemories } from "@/lib/api/client";
import type { LifeMemory, SimulationHistoryItem } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { labelSimulationType } from "@/lib/ui-labels";
import { EmptyState } from "@/components/ui/empty-state";
import { TableSkeleton } from "@/components/ui/skeleton";
import { History, Sparkles } from "lucide-react";

export function SimulationHistoryTabs({
  history,
  studentId,
}: {
  history: SimulationHistoryItem[];
  studentId: string;
}) {
  const [tab, setTab] = useState<"sessions" | "memories">("sessions");
  const [memories, setMemories] = useState<LifeMemory[]>([]);
  const [loadingMemories, setLoadingMemories] = useState(false);
  const [memoryError, setMemoryError] = useState("");
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  useEffect(() => {
    if (tab !== "memories") return;
    setLoadingMemories(true);
    setMemoryError("");
    getLifeMemories(studentId, 30)
      .then(setMemories)
      .catch(() => setMemoryError("记忆加载失败，请稍后重试。"))
      .finally(() => setLoadingMemories(false));
  }, [tab, studentId]);

  const removeMemory = async (memoryId: string) => {
    setDeletingId(memoryId);
    setMemoryError("");
    try {
      await deleteLifeMemory(memoryId);
      setMemories((prev) => prev.filter((m) => m.memoryId !== memoryId));
      setConfirmingId(null);
    } catch {
      setMemoryError("删除失败，这条记忆仍然保留。请稍后重试。");
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex gap-2" role="tablist" aria-label="模拟记录类型">
        <Button type="button" role="tab" aria-selected={tab === "sessions"} variant={tab === "sessions" ? "default" : "outline"} size="sm" onClick={() => setTab("sessions")}>
          练习记录
        </Button>
        <Button type="button" role="tab" aria-selected={tab === "memories"} variant={tab === "memories" ? "default" : "outline"} size="sm" onClick={() => setTab("memories")}>
          成长记忆
        </Button>
      </div>

      {tab === "sessions" ? (
        <Card>
          <CardHeader>
            <CardTitle>已记录的练习（{history.length}）</CardTitle>
          </CardHeader>
          <CardContent>
            {history.length === 0 ? (
              <EmptyState
                icon={<History className="h-5 w-5" />}
                title="还没有模拟记录"
                description="完成一次成长或求职模拟后，会话、得分与复盘链接会出现在这里。"
                action={
                  <div className="flex flex-wrap justify-center gap-2">
                    <Button asChild size="sm">
                      <Link href="/student/simulators/growth">开始成长模拟</Link>
                    </Button>
                    <Button asChild size="sm" variant="outline">
                      <Link href="/student/simulators/job">开始求职模拟</Link>
                    </Button>
                  </div>
                }
              />
            ) : (
              <div className="student-history-list">{history.map(item => <article className="student-history-item" key={item.sessionId}>
                <div className="student-history-score"><strong>{item.overallScore}</strong><span>评估得分</span></div>
                <div className="min-w-0 flex-1"><div className="flex flex-wrap gap-3 items-center"><Badge>{labelSimulationType(item.simulationType)}</Badge><time className="text-xs text-white/60">{item.createdAt}</time></div><h3 className="mt-3 font-semibold">{item.scene}</h3><p className="text-sm text-white/70 mt-2 leading-7">{item.summary}</p></div>
                <Link href={item.simulationType === "growth" ? "/student/simulators/growth" : "/student/simulators/job"} className="student-secondary">再练一次 →</Link>
              </article>)}</div>
            )}
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>成长记忆</CardTitle>
          </CardHeader>
          <CardContent>
            {memoryError ? (
              <p role="alert" className="mb-4 rounded-xl border border-rose-400/20 bg-rose-400/10 px-4 py-3 text-sm text-rose-100">
                {memoryError}
              </p>
            ) : null}
            {loadingMemories ? (
              <TableSkeleton rows={3} cols={1} />
            ) : memories.length === 0 ? (
              <EmptyState
                icon={<Sparkles className="h-5 w-5" />}
                title="成长记忆还是空的"
                description="完成带 Agent 结局的模拟后，系统会把关键经历沉淀为长期记忆，供后续模拟引用。"
              />
            ) : (
              <ul className="space-y-3">
                {memories.map((mem) => (
                  <li
                    key={mem.memoryId}
                    className="flex items-start justify-between gap-3 rounded-xl border border-white/10 bg-white/5 p-4"
                  >
                    <div>
                      <p className="text-sm text-white/85">{mem.memoryText}</p>
                      <div className="mt-2 flex flex-wrap gap-1">
                        {mem.keywords.map((k) => (
                          <Badge key={k} className="border border-white/20 bg-transparent text-xs">
                            {k}
                          </Badge>
                        ))}
                        <span className="self-center text-xs text-white/50">重要度 {mem.importance}</span>
                      </div>
                    </div>
                    <div className="flex shrink-0 gap-2">
                      {confirmingId === mem.memoryId ? (
                        <>
                          <Button type="button" variant="ghost" size="sm" onClick={() => setConfirmingId(null)} disabled={deletingId === mem.memoryId}>
                            取消
                          </Button>
                          <Button type="button" variant="destructive" size="sm" onClick={() => void removeMemory(mem.memoryId)} disabled={deletingId === mem.memoryId}>
                            {deletingId === mem.memoryId ? "删除中…" : "确认删除"}
                          </Button>
                        </>
                      ) : (
                        <Button type="button" variant="outline" size="sm" onClick={() => setConfirmingId(mem.memoryId)}>
                          删除
                        </Button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
