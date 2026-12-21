# 训练、评估与恢复

学生可以从目标岗位、课程项目或自定目标开始练习。系统按任务选择观察项，记录学生的作答、引用的材料和提示使用情况。复测沿用可比较的情境和量规。

## 如何判断一条能力证据

以项目答辩为例。基期 1,000 次访问带来 100 次转化，本期同样的访问量带来 120 次转化。转化率从 10% 增至 12%，提高了 2 个百分点，相对增长 20%。如果流量来源同时发生变化，学生还需要解释哪些证据支持自己的贡献。

评估时分别观察指标计算、证据归属和验证方案。材料不足的观察项可以留空。学生接受提示后的表现单独记录。独立作答进入成长估计的条件见[个人成长模型](../ADAPTLINK_3_GROWTH.md)。

## 从接口追踪一次练习

[训练接口](../../apps/api/app/api/routes/simulator_v2.py) 使用前缀 `/api/v1/simulator-v2`，需要学生登录。

| 操作 | 接口 | 可核查的行为 |
| --- | --- | --- |
| 检查能力 | `GET /capabilities` | 查看当前环境是否启用 V2 和可用的定制项。 |
| 创建练习 | `POST /sessions` | 生成任务快照，按账号和创建键处理重复请求。 |
| 提交作答 | `POST /sessions/{session_id}/actions` | 接收操作后返回 202，后续进度通过事件读取。 |
| 断线后继续读取 | `GET /sessions/{session_id}/events` | 使用 `Last-Event-ID` 恢复读取已保存的事件，重连时避免重复执行模型。 |
| 查看报告 | `GET /sessions/{session_id}/report` | 核对观察项、依据和材料来源。 |

相关实现见[训练引擎](../../apps/api/app/services/simulator_v2_engine.py)、[会话存储](../../apps/api/app/services/simulator_v2_repository.py)和[分享权限](../../apps/api/app/services/simulator_v2_shares.py)。

## 验证材料

- [场景和量规示例](SCENARIOS.md)说明判分依据。[运行时场景](../../apps/api/app/services/simulator_v2_scenarios.py)定义了程序实际使用的材料和锚点。
- [合成案例](fixtures/acceptance-cases.json)用于人工检查边界条件。自动化测试见[开发环境](../DEVELOPMENT.md#运行测试)。
- [模型评测脚本](../../apps/api/scripts/evaluate_simulator_v2.py)会调用配置的模型，使用合成回答检查评分和材料缺失时的表现。真实学习效果需要独立复测验证。
