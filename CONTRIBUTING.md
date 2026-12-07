# BusMind 协作规范

> 适用：答辩前（2026-12-14）与论文期（2026-12-31）。  
> 目标：每个 PR 能说清“为什么改、改了什么、怎么验、有什么风险”；每个任务能追到人、截止和验收。

## 1. 分支规则

- `main` 为唯一集成分支，**不直接 push**；所有改动走分支 + PR。
- 分支命名：
  - `feat/<scope>-<short>`：新功能
  - `fix/<scope>-<short>`：Bug 修复
  - `docs/<short>`：文档
  - `test/<short>`：测试
  - `chore/<short>`：工程/配置
- 一个 PR 只做一件事；不要把“代码修复 + 视频素材 + 论文草稿”混在一个 PR。
- 合并方式：Squash merge；合并后删除远程分支。

## 2. 提交信息

采用 Conventional Commits（中文 subject 可以）：

```text
<type>(<scope>): <一句话说明>

<为什么改 / 影响范围>
<验证命令或结果>
Refs: P0-01 / C01
```

常用 type：

| type | 用途 |
| --- | --- |
| `feat` | 新功能 |
| `fix` | Bug 修复 |
| `docs` | 文档/计划 |
| `test` | 测试 |
| `refactor` | 重构，不改行为 |
| `perf` | 性能 |
| `chore` | 构建/依赖/脚本 |

scope 建议：`backend`、`frontend`、`ai`、`db`、`model`、`video`、`paper`、`ppt`、`process`。

示例：

```text
fix(ai): align recommended route with related_routes

Add recommended_route_id and return all evidence routes so the answer,
card and explain action use the same route. Verified 5 preferences x
suggest/explain/alternative/fallback.

Refs: P0-02 / C04
```

禁止：`update`、`fix bug`、`提交`、`111` 这类无法判断内容的提交信息。

## 3. PR 要求

- 使用 `.github/pull_request_template.md`。
- 标题格式：`<type>(<scope>): <中文说明>`。
- 必须写：
  1. 关联任务编号（`P0-01`、`C01` 或 Issue 链接）；
  2. 改了什么/为什么；
  3. 验证命令与结果（后端 pytest/真实接口；前端 build/页面截图）；
  4. 风险、回滚方式、影响范围。
- UI 改动附截图或短视频；接口改动附请求/响应摘要（脱敏）。
- 不提交 `.env`、Key、密码、真实用户数据、完整日志中的敏感字段。
- PR 尽量小；超过 ~400 行或跨 3 个模块时拆分。

## 4. Review 与合并

- 至少 1 人 review；P0/P1 或涉及 AI/数据库/鉴权的 PR 需要 **owner + 组长** 两人确认。
- 后端 PR 至少跑：
  - `uv run --no-sync python -m pytest backend/tests -q`（或说明失败项与原因）
  - 相关真实接口/问题总表验收命令
- 前端 PR 至少跑：
  - `npm run build`
  - `npm run test:api-contract`（若本 PR 涉及契约）
  - 关键页面走查截图
- Review 关注：是否伪造数据、是否泄露密钥、是否破坏演示链路、是否更新文档/看板。

## 5. 代码冻结

- **2026-12-12 20:00 代码冻结**：之后只允许修“演示阻断”问题。
- 冻结后 PR 标题加 `[hotfix]`，必须写：影响哪个演示步骤、如何回归、谁验收。
- **2026-12-13 18:00 后不再改代码**，只改 PPT/视频/讲稿。

## 6. 任务与看板

- 任务看板：`docs/答辩与论文任务看板.csv`（可导入 Excel/飞书/Notion）。
- 详细计划：`docs/答辩与论文任务安排计划书.md`。
- 问题清单：`docs/答辩前测试与修复/问题总表.md`。
- 每日 22:30 站会：昨天完成 / 今天计划 / 阻塞；阻塞超过 2 小时必须在群里说。
- 任务状态：未开始 / 进行中 / 阻塞 / 待验收 / 已完成；每天站会后更新。

## 7. 文档与证据

- 测试/诊断文档统一放 `docs/答辩前测试与修复/`；答辩/论文计划放 `docs/` 根目录。
- 证据文件名带主题/日期；截图、JSON、日志均脱敏。
- 论文/PPT/视频的版本命名：`v1`、`v2`、`final`，不要用“最终版2真的最终”。
- 重要决策写进 PR 或计划书，不只留在聊天记录。
