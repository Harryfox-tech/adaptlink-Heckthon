# 开发环境

从 [README](../README.md) 完成依赖安装。下文的命令在仓库根目录运行，Python 命令使用已激活的虚拟环境。

## 配置 Web 与 API

将 [API 模板](../apps/api/.env.example) 和 [Web 模板](../apps/web/.env.example) 分别复制到同目录的 `.env`。已有配置时只补充需要的字段。

| 配置项 | 使用位置 | 用途 |
| --- | --- | --- |
| `DATABASE_URL` | API、Web | 使用同一个独立 PostgreSQL 开发库，按本机账号修改连接串。 |
| `API_BASE_URL` | Web 服务端 | 本机默认访问 `http://127.0.0.1:8000/api/v1`。 |
| `NEXT_PUBLIC_API_BASE_URL` | Web 构建 | 包含 `/api/v1` 的 API 地址，部分服务端路由使用此值。 |
| `CORS_ORIGINS` | API | 允许浏览器跨域直接请求 API 的 Web 来源，格式为 JSON 字符串数组。 |
| `SIMULATOR_V2_ENABLED` | API | 数据库迁移完成后设为 `true`，启用专项练习。 |
| `AI_PROVIDER` | API | 模板默认使用 `mock`。接入兼容 OpenAI 接口的服务时设为 `openai`。 |
| `OPENAI_API_KEY`、`OPENAI_MODEL`、`OPENAI_BASE_URL` | 调用模型的服务端 | 填写密钥、模型名和供应商接口地址。Web 直接调用模型的路由也需要对应配置。 |
| `SKILL_SHARED_TRAINING_ENABLED` | API | 本地源码默认关闭共同训练。使用 API 镜像时默认开启，详见[发布条件](PRODUCTION_DATA_AND_SKILL_RELEASES.md)。 |

根目录的 [环境模板](../.env.example) 供 Docker Compose 使用。从根目录启动 FastAPI 时，同名变量按进程环境、根目录 `.env`、`apps/api/.env` 的顺序取值。切换本地与容器环境时，先确认最终使用的数据库地址。

## 浏览器跨域配置

登录请求通过 Web 的 `/api/auth/login` 发出，通用业务请求通过同源的 `/api/v1` 转发。Next.js 在服务端访问 FastAPI。该路径可使用默认的空白名单 `[]`。

浏览器需要直接跨域访问 FastAPI 时，在 **API 服务** 上配置 `CORS_ORIGINS`。例如，只允许当前演示站点直连时，在 `.env` 中填写以下内容。

```dotenv
CORS_ORIGINS='["https://web-jsbgkifx.sealosbja.site"]'
```

在部署控制台直接填写 JSON 数组，省略包裹整个值的单引号。每个来源由协议、主机和可选端口组成。模板列出了两个本地开发来源，部署时按实际需要替换。通配符、账号信息、业务路径、查询参数和片段会导致配置校验失败。修改后重启 API 服务。

## 核对演示模式

1. 本地调试默认使用 `AI_PROVIDER=mock`。岗位偏好排序和成长估计可用测试数据独立验证。V2 训练评估调用模型失败时会保留失败状态，相关行为见[模拟器测试](../apps/api/tests/test_simulator_v2.py)。
2. 演示真实评估时，在 API 服务端配置 `AI_PROVIDER=openai`、`OPENAI_API_KEY`、`OPENAI_MODEL` 和供应商对应的 `OPENAI_BASE_URL`。使用 V2 训练室还需完成数据库迁移并启用 `SIMULATOR_V2_ENABLED`。链仔对话由 Web 服务端直接请求模型，需在 Web 服务端单独配置上述三个 `OPENAI_` 变量。
3. 用下面的命令对当前终端所连接的模型运行一次合成案例。该命令会发起模型请求，结果写入 Git 忽略的 `work/` 目录。

```sh
python apps/api/scripts/evaluate_simulator_v2.py --case terse_correct --output work/model-check.json
```

查看 `records[0]` 的 `status`、`usage` 和 `observations`，确认请求成功、有模型调用记录且引用能对应原回答。脚本也会保存失败的评测记录，请检查 `status` 是否为 `failed`。顶层 `model` 只记录配置值。该检查验证当前运行环境，演示时应以实际部署环境的调用记录为准。

## 初始化开发库

先创建空的 PostgreSQL 开发库，确认 `DATABASE_URL` 指向该库，再运行迁移。脚本按编号执行 [SQL 文件](../apps/api/migrations)。

```sh
python apps/api/scripts/migrate_simulator_v2.py
```

`--check` 仅检查模拟器早期版本。要验证成长记忆和岗位偏好，在开发库执行以下查询，结果应包含两张表的名称。

```sql
SELECT to_regclass('app_growth_notes'), to_regclass('app_student_job_preferences');
```

保存配置后重启 Web 和 API。模型服务未配置时，部分评估、对话和报告功能不可用。健康检查只确认 API 进程可以响应请求。

## 运行测试

在激活虚拟环境的终端执行以下命令。数据库集成测试默认跳过。需要运行时，请先阅读[测试库限制](ADAPTLINK_3_JOB_PATH.md#上线与验收)。

```sh
cd apps/api
python -m unittest discover -s tests -p "test_growth.py"
python -m unittest discover -s tests -p "test_job_ranker.py"
python -m unittest discover -s tests -p "test_simulator_v2*.py"
cd ../..
```

前端改动可在根目录运行 `npm run build:web`。检查首页、登录和改动涉及的工作台，确认空数据、切换账号和撤回授权后的显示。

[培养方案验收案例](curriculum-acceptance-cases.json)列出了五个专业的输入条件和检查目标。使用[验收脚本](../apps/api/scripts/run_competition_acceptance.py)时，通过 `--cases` 指定该文件。脚本会向指定的 API 提交分析任务，需要独立测试账号、授权资料和模型服务。

## 容器本地运行

将根目录的 `.env.example` 复制为 `.env`，填写容器可访问的数据库地址。Compose 启动 Web 和 API，数据库需单独准备并完成迁移。使用 Docker Desktop 访问宿主机上的 PostgreSQL 时，可把连接串的主机名设为 `host.docker.internal`。

```sh
docker compose up --build
```

Web 使用 `3000` 端口，API 使用 `8080` 端口。浏览器通过宿主机端口访问 API，Web 容器通过 `http://api:8080/api/v1` 访问同一服务。
