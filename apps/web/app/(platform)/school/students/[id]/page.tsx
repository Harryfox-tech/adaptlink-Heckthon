import { getSchoolStudentDetail } from "@/lib/api/client";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { cookies } from "next/headers";
import { ApiError } from "@/lib/api/client";
import { RecordError } from "@/components/organization/record-error";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  labelRiskLevel,
  labelSimulationType,
  labelTrend,
  warnBadgeClass,
} from "@/lib/ui-labels";

function courseHints(focusAreas: string[]) {
  const hints: string[] = [];
  if (focusAreas.join("|").includes("沟通"))
    hints.push("建议加入“结构化表达与业务汇报”课程单元。 ");
  if (focusAreas.join("|").includes("业务"))
    hints.push("建议增加“行业案例拆解”项目作业，强化业务理解。 ");
  if (focusAreas.join("|").includes("数据"))
    hints.push("建议补充“数据分析与可视化”实训任务。 ");
  if (hints.length === 0)
    hints.push("建议进入进阶企业课题，强化跨场景迁移能力。 ");
  return hints;
}

export default async function SchoolStudentDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  let detail;
  try {
    detail = await getSchoolStudentDetail(id, token);
  } catch (e) {
    const unavailable = e instanceof ApiError && [403, 404].includes(e.status);
    return (
      <RecordError
        people
        title={unavailable ? "学生画像暂不可访问" : "学生画像读取失败"}
        description={
          unavailable
            ? "当前高校账号尚未绑定该学生名册，不能读取学生画像。"
            : "服务连接未完成，请重试。"
        }
        backHref="/school/students"
        retryHref={unavailable ? undefined : `/school/students/${id}`}
      />
    );
  }
  const courseSuggestions = courseHints(detail.focusAreas);

  return (
    <div className="space-y-4">
      <OrganizationPageHeader
        backHref="/school/students"
        title={detail.name + "的能力画像"}
        description="汇总能力证据、风险原因、干预任务与课程优化建议，支撑导师分层指导。"
        tags={["能力证据", "风险原因", "干预任务", "课程建议", "就业准备度"]}
      />

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader>
            <CardTitle>{detail.name}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-muted-foreground">
            <p>专业：{detail.major}</p>
            <p>年级：{detail.grade}</p>
            <p>风险等级：{labelRiskLevel(detail.riskLevel)}</p>
            <p>综合评分：{detail.overallScore}</p>
            <Progress value={detail.overallScore} className="mt-2" />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>重点关注能力</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {detail.focusAreas.map((item) => (
                <Badge key={item} className={warnBadgeClass}>
                  {item}
                </Badge>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>能力快照（画像依据）</CardTitle>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>能力维度</TableHead>
                  <TableHead>分数</TableHead>
                  <TableHead>趋势</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {detail.abilitySnapshot.map((item) => (
                  <TableRow key={item.abilityKey}>
                    <TableCell>{item.abilityLabel}</TableCell>
                    <TableCell>{item.score}</TableCell>
                    <TableCell>{labelTrend(item.trend)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>干预计划</CardTitle>
          </CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>任务</TableHead>
                  <TableHead>优先级</TableHead>
                  <TableHead>负责人</TableHead>
                  <TableHead>截止</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {detail.interventions.map((item) => (
                  <TableRow key={`${item.title}-${item.dueDate}`}>
                    <TableCell>{item.title}</TableCell>
                    <TableCell>{item.priority}</TableCell>
                    <TableCell>{item.owner}</TableCell>
                    <TableCell>{item.dueDate}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>课程与项目优化建议</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-muted-foreground">
            {courseSuggestions.map((item) => (
              <p
                key={item}
                className="rounded-lg border border-border bg-muted/60 p-3"
              >
                {item}
              </p>
            ))}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>最近模拟记录</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>会话 ID</TableHead>
                <TableHead>类型</TableHead>
                <TableHead>得分</TableHead>
                <TableHead>摘要</TableHead>
                <TableHead>时间</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {detail.latestSimulations.map((item) => (
                <TableRow key={item.sessionId}>
                  <TableCell>{item.sessionId}</TableCell>
                  <TableCell>
                    {labelSimulationType(item.simulationType)}
                  </TableCell>
                  <TableCell>{item.overallScore}</TableCell>
                  <TableCell>{item.summary}</TableCell>
                  <TableCell>{item.createdAt}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
