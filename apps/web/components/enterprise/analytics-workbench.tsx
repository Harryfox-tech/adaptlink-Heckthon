"use client";

import { useState } from "react";
import { filterEnterpriseAnalytics } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { WorkspaceEmpty, WorkspaceField, WorkspaceNotice, WorkspacePending } from "@/components/organization/workspace-feedback";
import Link from "next/link";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

export function EnterpriseAnalyticsWorkbench({
  initialData,
}: {
  initialData: {
    channel_rows: { channel: string; conversion: number; quality: string; schools: string; note: string }[];
    heat_rows: { school: string; applicants: number; fit: string; gap: string }[];
    gap_trend: Record<string, number>;
  };
}) {
  const [jobFamily, setJobFamily] = useState("");
  const [school, setSchool] = useState("");
  const [abilityGap, setAbilityGap] = useState("");
  const [timeRange, setTimeRange] = useState("");
  const [data, setData] = useState(initialData);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  if (initialData.channel_rows.length === 0 && initialData.heat_rows.length === 0 && Object.keys(initialData.gap_trend).length === 0) {
    return <WorkspaceEmpty scene="reports" title="来源分析需要真实记录" description="当前企业的渠道、授权院校与能力评价来源尚未接入，因此不能计算这些维度的图表。已有投递材料仍可单独复核。" href="/enterprise/applications" action="查看投递收件箱" />;
  }

  const query = async () => {
    setLoading(true);
    setError("");
    try {
      const next = await filterEnterpriseAnalytics(null, { jobFamily, school, abilityGap, timeRange });
      setData(next);
    } catch { setError("查询失败，请检查网络后重试。当前结果已保留。"); }
    finally { setLoading(false); }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader><CardTitle>联动筛选器</CardTitle></CardHeader>
        <CardContent><form className="space-y-5" onSubmit={event => { event.preventDefault(); void query(); }}>
          <div className="grid gap-3 md:grid-cols-4">
            <WorkspaceField id="analytics-jobFamily" label="岗位族"><Input id="analytics-jobFamily" disabled={loading} placeholder="如：产品" value={jobFamily} onChange={(e) => setJobFamily(e.target.value)} /></WorkspaceField>
            <WorkspaceField id="analytics-school" label="来源院校"><Input id="analytics-school" disabled={loading} placeholder="如：院校名称" value={school} onChange={(e) => setSchool(e.target.value)} /></WorkspaceField>
            <WorkspaceField id="analytics-abilityGap" label="能力缺口"><Input id="analytics-abilityGap" disabled={loading} placeholder="如：指标分析" value={abilityGap} onChange={(e) => setAbilityGap(e.target.value)} /></WorkspaceField>
            <WorkspaceField id="analytics-timeRange" label="时间范围"><Input id="analytics-timeRange" disabled={loading} placeholder="如：近 30 天" value={timeRange} onChange={(e) => setTimeRange(e.target.value)} /></WorkspaceField>
          </div>
          <div className="flex gap-2">
            <Button type="submit" disabled={loading}>{loading ? "筛选中..." : "执行筛选"}</Button>
          </div>
          {loading && <WorkspacePending>正在查询已记录的数据…</WorkspacePending>}{error && <WorkspaceNotice tone="error">{error}</WorkspaceNotice>}
        </form></CardContent>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>能力缺口趋势（近30天）</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm text-muted-foreground">
            {Object.entries(data.gap_trend).map(([k, v]) => (
              <div key={k}>
                <div className="mb-1 flex items-center justify-between"><span>{k}</span><span className="tabular-nums text-muted-foreground">{v}</span></div>
                <div className="h-2 rounded-full bg-muted/60">
                  <div className="h-2 rounded-full bg-primary" style={{ width: `${Math.max(0,Math.min(100,v))}%` }} />
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>院校来源热力概览</CardTitle></CardHeader>
          <CardContent>
            <Table><TableHeader><TableRow><TableHead>院校</TableHead><TableHead>候选人数</TableHead><TableHead>平均适配度</TableHead><TableHead>主要缺口</TableHead></TableRow></TableHeader>
              <TableBody>{data.heat_rows.map((row) => <TableRow key={row.school}><TableCell className="font-qdisplay font-medium text-foreground">{row.school}</TableCell><TableCell>{row.applicants}</TableCell><TableCell>{row.fit}</TableCell><TableCell>{row.gap}</TableCell></TableRow>)}</TableBody></Table>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>渠道质量对比</CardTitle></CardHeader>
        <CardContent>
          <Table><TableHeader><TableRow><TableHead>渠道</TableHead><TableHead>转化率</TableHead><TableHead>质量评级</TableHead><TableHead>来源院校特征</TableHead><TableHead>运营建议</TableHead></TableRow></TableHeader>
            <TableBody>{data.channel_rows.map((row) => <TableRow key={row.channel}><TableCell className="font-qdisplay font-medium text-foreground">{row.channel}</TableCell><TableCell>{row.conversion}%</TableCell><TableCell>{row.quality}</TableCell><TableCell>{row.schools}</TableCell><TableCell>{row.note}</TableCell></TableRow>)}</TableBody></Table>
        </CardContent>
      </Card>
    </div>
  );
}
