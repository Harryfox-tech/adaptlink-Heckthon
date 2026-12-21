# 京才 AdaptLink

AdaptLink 帮助学生围绕目标岗位反复练习，把本人独立完成的任务整理成可核查、可撤回的求职证据。企业可以发布岗位、查看投递，高校可以根据岗位需求和课程材料分析培养方案。

[本地运行](#本地运行) · [技术文档](#技术文档) · [参与贡献](#参与贡献) · [安全反馈](SECURITY.md) · [MIT 许可](LICENSE)

## 从一个岗位开始

| 角色 | 在平台上可以做什么 |
| --- | --- |
| 学生 | 关注岗位，核对简历尚未覆盖的要求，接续练习，复测后选择要展示的名片证据。 |
| 企业 | 发布岗位和技能要求，在投递记录中查看候选人授权的材料并记录面试反馈。 |
| 高校 | 导入培养方案，对照课程与岗位技能，比较不同调整方案的资源需求和约束。 |

链仔可以调用平台工具查询岗位、接续任务和读取已授权的待办。岗位排序根据当前账号的反馈重算。成长模型按情境、量规和难度估计能力区间。个人笔记与简历正文不会自动进入共同训练。

## 本地运行

使用 Node.js 20 或 22、npm 和 Python 3.12。以下步骤先启动首页和 API。持久化、专项练习和模型评估的配置见[开发环境](docs/DEVELOPMENT.md)。

```sh
git clone https://github.com/Harryfox-tech/adaptlink-Heckthon.git
cd adaptlink-Heckthon
python -m venv .venv
```

在第一个终端激活虚拟环境。PowerShell 使用 `.\.venv\Scripts\Activate.ps1`，macOS 和 Linux 使用 `source .venv/bin/activate`。然后在仓库根目录运行以下命令。

```sh
python -m pip install -r apps/api/requirements.txt
npm ci
npm run dev:api
```

在第二个终端进入同一仓库根目录，运行 `npm run dev:web`。

- 打开 [Web 首页](http://localhost:3000) 查看三端入口。
- 打开 [API 健康检查](http://127.0.0.1:8000/health) 确认 `status` 为 `ok`，在 [API 文档](http://127.0.0.1:8000/docs) 查看接口。
- 新环境的岗位和投递列表可能为空。要体验岗位练习，可先配置独立的 PostgreSQL 开发库和模型服务，再用企业账号发布有权使用的岗位。

## 技术文档

[Web 前端](apps/web) 使用 Next.js、React 和 TypeScript。[API 服务](apps/api) 使用 FastAPI、LangGraph 和 PostgreSQL。

| 想了解的内容 | 阅读入口 |
| --- | --- |
| 本地配置、迁移和测试 | [开发环境](docs/DEVELOPMENT.md) |
| 推荐如何响应关注和撤销 | [岗位排序与持续练习](docs/ADAPTLINK_3_JOB_PATH.md) |
| 如何评估独立作答并选择复测任务 | [训练与量规](docs/simulator-agent-v2/README.md) · [个人成长模型](docs/ADAPTLINK_3_GROWTH.md) |
| 岗位技能如何推断、验证和更新 | [预训练与基线](docs/SKILL_PRETRAINED_MODEL.md) · [反馈学习](docs/SKILL_FEEDBACK_LEARNING.md) · [授权与模型发布](docs/PRODUCTION_DATA_AND_SKILL_RELEASES.md) |

## 参与贡献

提交问题时请附上运行环境、复现步骤和预期结果。提交 Pull Request 时请说明改动影响的角色、验证方法和结果。涉及账号或分享权限的功能，请覆盖跨账号访问和授权撤回。请使用合成测试材料，安全问题按[安全说明](SECURITY.md)私下反馈。

项目原创代码采用 [MIT 许可](LICENSE)。首页桌面交互改编自 [Rubens Design](https://rubens.design/)。学生桌面使用的图标和样式见[第三方署名与许可](apps/web/public/student-desktop/THIRD_PARTY_NOTICES.txt)。
