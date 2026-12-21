"use client";
export class WorkspaceRequestError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "WorkspaceRequestError";
  }
}

export async function workspaceRequest<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, { cache: "no-store", ...options });
  } catch {
    throw new Error("网络连接失败，请检查网络后重试。填写内容已保留。");
  }
  if (!response.ok) {
    if (response.status === 401)
      throw new Error("登录已失效，请重新登录后继续。");
    if (response.status === 403)
      throw new Error("当前账号没有执行此操作的权限。");
    if (response.status === 404)
      throw new Error("记录不存在或已不可访问，请刷新列表。");
    if (response.status === 400 || response.status === 422)
      throw new Error("提交未完成，请检查必填信息和格式后重试。");
    throw new WorkspaceRequestError(
      response.status,
      "服务暂时不可用，请稍后重试。填写内容已保留。",
    );
  }
  return response.json() as Promise<T>;
}
