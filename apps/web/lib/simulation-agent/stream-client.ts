import type { AgentStepResult } from "./types";

type SseHandlers = {
  onTrace?: (line: string) => void;
};

async function consumeAgentSse(
  res: Response,
  interrupted: string,
  handlers?: SseHandlers,
): Promise<AgentStepResult> {
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as { error?: unknown } | null;
    if (typeof body?.error === "string" && /[\u3400-\u9fff]/.test(body.error)) {
      throw new Error(body.error);
    }
    if (res.status === 401 || res.status === 403) throw new Error("登录状态已失效，请重新登录。");
    if (res.status === 404) throw new Error("这次练习已失效，请返回并重新开始。");
    throw new Error(interrupted);
  }

  const reader = res.body?.getReader();
  if (!reader || !res.headers.get("content-type")?.includes("text/event-stream")) {
    throw new Error(interrupted);
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let event = "message";
  let data: string[] = [];
  let result: AgentStepResult | undefined;

  function consumeLine(line: string) {
    if (line !== "") {
      const colon = line.indexOf(":");
      if (colon > 0) {
        const value = line.slice(colon + 1).replace(/^ /, "");
        if (line.startsWith("event:")) event = value;
        if (line.startsWith("data:")) data.push(value);
      }
      return;
    }
    const name = event;
    const payload = data.join("\n");
    event = "message";
    data = [];
    if (!payload || !["trace", "result", "error"].includes(name)) return;

    let parsed;
    try {
      parsed = JSON.parse(payload);
    } catch {
      throw new Error(interrupted);
    }
    if (name === "trace" && typeof parsed?.line === "string") {
      handlers?.onTrace?.(parsed.line);
    } else if (name === "result" && typeof parsed?.episode?.episodeId === "string") {
      result = parsed as AgentStepResult;
    } else if (name === "error") {
      if (parsed?.code === "EPISODE_NOT_FOUND") throw new Error("这次练习已失效，请返回并重新开始。");
      if (parsed?.code === "EPISODE_COMPLETED") throw new Error("这次练习已经结束，无法继续作答。");
      if (typeof parsed?.error === "string" && /[\u3400-\u9fff]/.test(parsed.error)) {
        throw new Error(parsed.error);
      }
      throw new Error(interrupted);
    }
  }

  try {
    while (!result) {
      const { done, value } = await reader.read().catch(() => { throw new Error(interrupted); });
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      let newline: number;
      while (!result && (newline = buffer.indexOf("\n")) >= 0) {
        consumeLine(buffer.slice(0, newline).replace(/\r$/, ""));
        buffer = buffer.slice(newline + 1);
      }
    }
    if (!result) throw new Error(interrupted);
    return result;
  } finally {
    void reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

export async function startSimulationAgentStream(
  input: {
    studentId: string;
    simulationType: "growth" | "job";
    target: string;
  },
  handlers?: SseHandlers,
): Promise<AgentStepResult> {
  const interrupted = "练习连接中断。当前设置已保留，请稍后重试。";
  const res = await fetch("/api/simulations/agent/start/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
    cache: "no-store",
  }).catch(() => { throw new Error(interrupted); });
  return consumeAgentSse(res, interrupted, handlers);
}

export async function actSimulationAgentStream(
  episodeId: string,
  choice: string,
  handlers?: SseHandlers,
): Promise<AgentStepResult> {
  const interrupted = "练习连接中断。当前作答已保留，请稍后重试。";
  const res = await fetch("/api/simulations/agent/act/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ episodeId, choice }),
    cache: "no-store",
  }).catch(() => { throw new Error(interrupted); });
  return consumeAgentSse(res, interrupted, handlers);
}
