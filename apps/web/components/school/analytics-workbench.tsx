"use client";

import { WorkspaceEmpty, WorkspaceNotice } from "@/components/organization/workspace-feedback";
import { useState, type ReactNode } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

export function SchoolAnalyticsWorkbench({
  initialRows,
}: {
  initialRows: { type: string; focus: string; output: string }[];
}) {
  const [timeRange, setTimeRange] = useState("");
  const [school, setSchool] = useState("");
  const [major, setMajor] = useState("");
  const [version, setVersion] = useState("");

  return (
    <div className="space-y-6"><WorkspaceNotice>以下参数仅保留在当前页面，不会保存或生成报告。校级数据授权与文件生成服务接入后，才能开放导出。</WorkspaceNotice>
      <Card><CardHeader><CardTitle>报告参数草案</CardTitle></CardHeader><CardContent className="grid gap-3 md:grid-cols-4"><ReportField id="report-time" label="时间范围"><Input id="report-time" placeholder="如：2026 Q4" name="timeRange" value={timeRange} onChange={(e) => setTimeRange(e.target.value)} /></ReportField><ReportField id="report-school" label="学院"><Input id="report-school" name="school" value={school} onChange={(e) => setSchool(e.target.value)} /></ReportField><ReportField id="report-major" label="专业"><Input id="report-major" name="major" value={major} onChange={(e) => setMajor(e.target.value)} /></ReportField><ReportField id="report-version" label="报告版本"><Input id="report-version" name="version" value={version} onChange={(e) => setVersion(e.target.value)} /></ReportField></CardContent></Card>
      <Card><CardHeader><CardTitle>报告模板示例</CardTitle></CardHeader><CardContent>{!initialRows.length ? <WorkspaceEmpty scene="reports" title="暂无可用报告模板" description="当前账号暂无报告模板，学生主动分享的训练摘要可以单独查看。" href="/school/training-reports" action="查看授权训练摘要" /> : <Table><TableHeader><TableRow><TableHead>模板类型</TableHead><TableHead>核心关注</TableHead><TableHead>输出对象</TableHead></TableRow></TableHeader><TableBody>{initialRows.map((row) => <TableRow key={row.type}><TableCell className="font-qdisplay font-medium text-foreground">{row.type}</TableCell><TableCell>{row.focus}</TableCell><TableCell>{row.output}</TableCell></TableRow>)}</TableBody></Table>}</CardContent></Card>
      <Card><CardHeader><CardTitle>文件导出暂不可用</CardTitle></CardHeader><CardContent><p className="text-sm text-muted-foreground">当前只有报告模板和参数草案，没有绑定高校学生名册，也没有生成 PDF、PNG 或 CSV 文件的服务。完成校级数据授权与报告生成后才能开放导出。</p></CardContent></Card>
    </div>
  );
}

function ReportField({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return <div className="space-y-1.5"><label htmlFor={id} className="text-sm text-muted-foreground">{label}</label>{children}</div>;
}
