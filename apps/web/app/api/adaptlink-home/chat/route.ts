import { z } from "zod";
import cases from "@/public/adaptlink-home-assets/case-studies.json";

const messageSchema = z.object({
  message: z.string().trim().min(1).max(2000),
  history: z.array(z.object({ role: z.enum(["user", "assistant"]), content: z.string().max(2400) })).max(8).default([]),
});

const topics = [
  { slug: "practice", terms: /面试|模拟|练习|训练|复盘|interview|practice/i },
  { slug: "career", terms: /名片|简历|投递|招聘|求职|岗位|resume|apply|candidate/i },
  { slug: "education", terms: /高校|培养|课程|产教|专业|教育|university|curriculum/i },
  { slug: "agent", terms: /链仔|助手|工具|agent|assistant/i },
  { slug: "platform", terms: /平台|功能|三端|AdaptLink|platform/i },
];
const nextStep: Record<string, string> = {
  practice: "学生登录后打开面试练习，填写目标岗位和背景即可开始。也可以从能力训练室自定义任务。",
  career: "学生可在「我的求职名片」编辑并控制分享。收到投递的企业，从「投递收件箱」打开已共享名片。",
  education: "高校登录后进入「专业与课程」，选择专业和培养方案。企业可从产教适配查看相同范围的岗位与技能需求。",
  agent: "首页窗口可以了解流程。登录后，从工作台里的链仔入口继续处理真实任务。",
  platform: "在桌面点开「三端」查看角色，或打开「案例」了解定制面试、岗位投递和培养诊断。",
};

export async function POST(request: Request) {
  const input = messageSchema.safeParse(await request.json().catch(() => null));
  if (!input.success) return Response.json({ error: "请填写不超过 2,000 字的问题。" }, { status: 400 });

  const { message, history } = input.data;
  const lastQuestion = [...history].reverse().find(turn => turn.role === "user")?.content ?? "";
  const topic = topics.find(item => item.terms.test(message)) ?? topics.find(item => item.terms.test(lastQuestion));
  const selected = cases.find(item => item.slug === topic?.slug);
  const intro = selected?.sections.find(section => section.type === "intro");
  const response = intro?.summary && selected
    ? `${intro.summary}\n\n${nextStep[selected.slug]}`
    : /TAI|证据|评分|能力/i.test(message)
      ? "TAI 用于整理能力表现的依据。训练报告区分独立与辅助观察，可回查学生作答的原文和所在任务。面试的综合反馈按整场对话生成。"
      : "这里可以了解 AdaptLink 的功能。可以问我如何定制面试、怎样展示求职名片、企业怎样查看投递，或高校怎么诊断培养方案。";
  const body = `data: ${JSON.stringify({ token: response })}\n\ndata: [DONE]\n\n`;
  return new Response(body, { headers: { "Content-Type": "text/event-stream; charset=utf-8", "Cache-Control": "no-store" } });
}
