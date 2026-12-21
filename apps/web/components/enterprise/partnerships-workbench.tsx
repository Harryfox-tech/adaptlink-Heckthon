"use client";

import { useState } from "react";
import { queryEnterprisePartnerships } from "@/lib/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { WorkspaceEmpty, WorkspaceField, WorkspaceNotice, WorkspacePending } from "@/components/organization/workspace-feedback";
import Link from "next/link";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

export function EnterprisePartnershipsWorkbench({
  initialData,
}: {
  initialData: {
    schools: { school: string; active: number; fit: string; contact: string; score: string }[];
    activities: { date: string; item: string; owner: string; status: string }[];
  };
}) {
  const [query, setQuery] = useState("");
  const [data, setData] = useState(initialData);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  if (initialData.schools.length === 0 && initialData.activities.length === 0) {
    return <WorkspaceEmpty scene="partnerships" title="从一个合作需求开始" description="当前企业尚无关联的院校联系人或活动排期。可以先发布明确的技术需求，让高校了解合作方向。" href="/enterprise/demands/new" action="发布技术需求" />;
  }

  const runQuery = async () => {
    setLoading(true);
    setError("");
    try {
      const next = await queryEnterprisePartnerships(null, query);
      setData(next);
    } catch { setError("查询失败，请检查网络后重试。当前结果已保留。"); }
    finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      <Card><CardHeader><CardTitle>对话式检索</CardTitle></CardHeader><CardContent className="space-y-3"><form className="space-y-4" onSubmit={event => { event.preventDefault(); void runQuery(); }}><WorkspaceField id="partnership-query" label="合作记录关键词"><Input id="partnership-query" placeholder="输入院校名称或合作方向" disabled={loading} value={query} onChange={(e) => setQuery(e.target.value)} /></WorkspaceField><Button type="submit" disabled={loading}>{loading ? "查询中…" : "查询合作记录"}</Button></form>{loading && <WorkspacePending>正在查询已记录的数据…</WorkspacePending>}{error && <WorkspaceNotice tone="error">{error}</WorkspaceNotice>}</CardContent></Card>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2"><CardHeader><CardTitle>合作院校与联系人</CardTitle></CardHeader><CardContent><Table><TableHeader><TableRow><TableHead>院校</TableHead><TableHead>活跃候选人</TableHead><TableHead>岗位适配</TableHead><TableHead>联系人</TableHead><TableHead>协同评分</TableHead></TableRow></TableHeader><TableBody>{data.schools.map((row) => <TableRow key={row.school}><TableCell className="font-qdisplay font-medium text-foreground">{row.school}</TableCell><TableCell>{row.active}</TableCell><TableCell>{row.fit}</TableCell><TableCell>{row.contact}</TableCell><TableCell>{row.score}</TableCell></TableRow>)}</TableBody></Table></CardContent></Card>
        <Card><CardHeader><CardTitle>发起新合作</CardTitle></CardHeader><CardContent className="space-y-4 text-sm text-muted-foreground"><p>整理招聘或技术需求，为合作方提供明确的职责、交付与能力要求。</p><Link href="/enterprise/jobs" className="organization-secondary">管理招聘岗位</Link><Link href="/enterprise/demands/new" className="organization-secondary">发布技术需求</Link></CardContent></Card>
      </div>

      <Card><CardHeader><CardTitle>活动排期</CardTitle></CardHeader><CardContent><Table><TableHeader><TableRow><TableHead>日期</TableHead><TableHead>活动</TableHead><TableHead>负责人</TableHead><TableHead>状态</TableHead></TableRow></TableHeader><TableBody>{data.activities.map((item) => <TableRow key={`${item.date}-${item.item}`}><TableCell>{item.date}</TableCell><TableCell>{item.item}</TableCell><TableCell>{item.owner}</TableCell><TableCell>{item.status}</TableCell></TableRow>)}</TableBody></Table></CardContent></Card>
    </div>
  );
}
