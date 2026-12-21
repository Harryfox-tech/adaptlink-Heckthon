# 开发环境

从 [README](../README.md) 完成依赖安装。下文的命令在仓库根目录运行，Python 命令使用已激活的虚拟环境。

## 配置 Web 与 API

将 [API 模板](../apps/api/.env.example) 和 [Web 模板](../apps/web/.env.example) 分别复制到同目录的 `.env`。已有配置时只补充需要的字段。

| 配置项 | 使用位置 | 用途 |
| --- | --- | --- |
| `DATABASE_URL` | API、Web | 使用同一个独立 PostgreSQL 开发库，按本机账号修改连接串。 |
| `API_BASE_URL` | Web 服务端 | 本机默认访问 `http://127.0.0.1:8000/api/v1`。 |
| `NEXT_PUBLIC_API_BASE_URL` | Web 浏览器端 | 浏览器可访问的 API 地址，包含 `/api/v1`。构建时写入前端。 |
| `SIMULATOR_V2_ENABLED` | API | 数据库迁移完成后设为 `true`，启用专项练习。 |
| `AI_PROVIDER` | API | 模板默认使用 `mock`。接入兼容 OpenAI 接口的服务时设为 `openai`。 |
| `OPENAI_API_KEY`、`OPENAI_MODEL`、`OPENAI_BASE_URL` | 调用模型的服务端 | 填写密钥、模型名和供应商接口地址。Web 直接调用模型的路由也需要对应配置。 |
| `SKILL_SHARED_TRAINING_ENABLED` | API | 本地源码默认关闭共同训练。使用 API 镜像时默认开启，详见[发布条件](PRODUCTION_DATA_AND_SKILL_RELEASES.md)。 |

根目录的 [环境模板](../.env.example) 供 Docker Compose 使用。从根目录启动 FastAPI 时，同名变量按进程环境、根目录 `.env`、`apps/api/.env` 的顺序取值。切换本地与容器环境时，先确认最终使用的数据库地址。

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
