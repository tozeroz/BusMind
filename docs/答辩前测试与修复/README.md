# BusMind 答辩前测试与修复交接

> 测试日期：2026-12-08（Asia/Shanghai）  
> 项目路径：`E:\大学\26小学期\code`  
> 分支/提交：`codex/ecs-database-recovery` / `b2a74ad`  
> 范围：测试、诊断、交接；不重建数据库、不修改共享 `.env`、不提交 Git、不重训模型、不批量发邮件或大量消耗模型额度。

## 0. 一句话结论

当前环境比任务假设更完整：**新 ECS 数据库、SSH 隧道、后端 8001、前端 5173、LTA 实时刷新、DeepSeek 调用都实际可用**，推荐接口和助手主链路已跑通。

但答辩前有两个必须先处理的演示风险：

1. **P0-01：当前库里没有任何用户账号，且注册验证码的 QQ SMTP 登录失败。** 正常“打开页面 → 登录 → 进首页”的演示链路目前走不通；本次页面测试是用浏览器占位 token 进入首页的，**不能算登录联调通过**。
2. **P0-02：助手回答推荐的线路、页面“关联路线”卡片、点“为什么推荐”解释的线路可能不是同一条。** 真实接口已复现：回答写 Bus 854，卡片显示 Bus 852；或在 Bus 854 被截断出 `related_routes` 后，本地 fallback 仍回答 854 而卡片只能显示 852。

此外还有：个人中心在登录过期（401）/空数据时仍展示 `demo_client`、假收藏、假历史；线路/客流/车辆页面没有注册路由；无路线时前端显示英文错误；测试与契约基线是红的；首次检索冷启动约 15 秒、首页地图数据约 16.5 MB（解压后）。

**建议先按《问题总表》的 P0/P1 修复，再做一次真实账号登录 + 首页检索 + AI 多轮的完整走查，最后按《测试记录与验收清单》的演示流程彩排。**

## 1. 当前实际状态（本次实测）

| 项目 | 实测结果 | 证据 |
| --- | --- | --- |
| 数据库 | `127.0.0.1:3307` 可达；MySQL `8.4.13-0ubuntu0.26.04.2`；库 `busmind`；17 张表/视图 | `evidence/runtime-snapshot.json` |
| 数据规模 | 站点 5,210；线路 805；站序 26,972；车辆 935；历史客流 609,745；到站/ETA/客载各约 1,295 | 同上 |
| 数据库账号 | 受限账号，仅 `SELECT/INSERT/UPDATE/DELETE ON busmind.*`，`SHOW VIEW` 被拒 | 同上 |
| 动态数据新鲜度 | 到站/ETA/客载/车辆 `2026-12-08 00:19:29`（测试时约 1 分钟前） | 同上 |
| 历史客流 | `record_time` 最大 `2026-10-01 23:00:00`；是月份/日类型/小时聚合，不是 10 月 1 日当天实测 | 同上 |
| 道路速度 | 最新 `2026-12-07 20:55:41`，测试时已约 3.5 小时；仅 5,000 条真实记录，采集不完整 | 同上 |
| 用户账号 | `user_account = 0`，验证码表、收藏/历史表均为 0 | 同上 |
| 后端 | `127.0.0.1:8001` 健康；OpenAPI 79 个操作 | `evidence/live-api-summary.json` |
| 前端 | `127.0.0.1:5173` 可打开；`npm run build` 通过 | `evidence/frontend-build.txt` |
| 前端契约测试 | 失败：契约 75 条，断言仍写 72 条 | `evidence/frontend-contract.txt` |
| 前端 live smoke | 失败：取前两个站点做推荐，真实数据无路线，脚本中止 | `evidence/frontend-live-smoke.txt` |
| 后端 pytest | 200 项：91 passed / 31 failed / 78 errors | `evidence/pytest-full.txt` |
| LTA | 调度器约每 60 秒刷新；`/map/bus-arrival` 实际返回 9 条到站 | `evidence/live-api.json` |
| DeepSeek | 真实 Key 可用；助手 `completed`、`fallback=false` | `evidence/ai-consistency.json` |
| QQ SMTP | TCP 可达、EHLO 成功、登录阶段被服务器断开；验证码接口 HTTP 500 / 50001 | `evidence/smtp-check.json`、`evidence/register-email-api.json` |

### 关于“旧库过期 / 新服务器是 Windows”的任务假设

- 当前实际连到的是**新 ECS 上恢复后的 Linux MySQL**（Ubuntu 26.04 构建），不是旧库；业务数据已恢复，但旧用户账号没有恢复，所以 `user_account=0`。
- 任务提到“新服务器最近截图为 Windows Server 2022”。本次没有 SSH 登录服务器，只通过数据库版本和连接链路验证了**当前运行实例是 Linux MySQL**。如果控制台截图仍显示 Windows，说明截图与实际运行实例可能不是同一时间/同一台，需运维核对；**但当前数据库链路确实可用，不能按“不可用”处理**。
- 共享 `.env` 仍指向 `127.0.0.1:3307` SSH 隧道，测试期间没有修改；隧道进程和 3307 端口在测试时均正常。

## 2. 八份文档怎么用

| 文档 | 给谁 | 用途 |
| --- | --- | --- |
| [README.md](./README.md) | 全队 | 结论、环境、演示流程、边界 |
| [问题总表.md](./问题总表.md) | 全队/组长 | 21 个问题的完整字段、优先级、验收口径 |
| [前端修复指南.md](./前端修复指南.md) | 前端负责人 | 按文件给出可照做的修改与验证 |
| [后端修复指南.md](./后端修复指南.md) | 后端负责人 | 账号/邮件、AI 一致性、意图、测试基线等 |
| [前后端联调清单.md](./前后端联调清单.md) | 前后端共同 | 接口、枚举、字段、鉴权、超时、跨域核对 |
| [大模型问答优化建议.md](./大模型问答优化建议.md) | 后端/AI 负责人 | 答辩前必做与后续优化，不默认上 RAG |
| [天气实时接入说明.md](./天气实时接入说明.md) | 全队/前端/后端 | NEA 数据源、接口、缓存降级、浮层与验证 |
| [测试记录与验收清单.md](./测试记录与验收清单.md) | 全队/验收人 | 命令、结果、证据、演示流程与勾选验收 |

建议顺序：**先读本页 → 打开问题总表 → 各负责人按指南改 → 按联调清单自测 → 按测试记录彩排**。不要只改代码不看验收方式。

## 3. 答辩前优先处理的 7 件事

| 顺序 | 问题 | 为什么现在做 | 负责人 |
| --- | --- | --- | --- |
| 1 | P0-01 账号 + SMTP | 没有账号就无法从登录页进入首页；这是演示第一步 | 后端/运维/组长 |
| 2 | P0-02 AI 回答/卡片/解释一致 | AI 是演示亮点，回答与卡片矛盾最容易被追问 | 后端 + 前端 |
| 3 | P1-01 “不太挤”偏好 | 首页快捷问题就是“哪条路线不太挤”，当前发的是 balanced | 前端 + 后端 |
| 4 | P1-02 首轮意图缺口 | “从 A 到 B”“帮我找路线”“最快”会被当成 QA 追问 | 后端 |
| 5 | P1-04 个人中心伪数据 | 登录过期（401）也显示 `demo_client`、假收藏/假历史，影响可信度 | 前端 |
| 6 | P1-05 页面路由决策 | `/lines`、`/passenger-flow`、`/vehicles` 未注册，链接会回登录页 | 前端/组长 |
| 7 | P1-08 冷启动/首屏 | 首次检索约 14.7 秒、地图数据约 16.5 MB；演示现场可能卡 | 后端 + 前端 |

P1-07（测试基线）不直接影响演示，但会影响“改完有没有回归”的判断，建议和上面并行做。

## 4. 建议演示流程与当前就绪状态

详见《测试记录与验收清单》第 5 节。摘要：

| 步骤 | 操作 | 当前状态 | 需要先做什么 |
| --- | --- | --- | --- |
| 1 | 打开 `http://127.0.0.1:5173`，用演示账号登录 | **阻塞** | 修复 SMTP 或预置账号；真实登录一次 |
| 2 | 进入 `/home`，地图加载 | 基本就绪 | 预热门票/等待地图数据；确认网络 |
| 3 | 起点 `Yishun Int` → 终点 `Opp Khatib Stn Exit A`，检索 | 就绪但慢 | 首次约 15 秒，建议演示前预热 |
| 4 | 选择推荐路线，地图定位/详情卡 | 就绪 | 无 |
| 5 | 打开 AI，问“哪条最快/不太挤” | 就绪但有问题 | 先修 P0-02、P1-01 |
| 6 | “为什么推荐”“换一条”“地图查看” | 就绪但有问题 | 修 P1-03，检查卡片一致性 |
| 7 | 个人中心 | **不建议演示** | 修 P1-04，或明确说只演示首页 |
| 8 | 管理端 | **阻塞** | 需要 admin 账号；否则不要放进演示脚本 |

建议 10 分钟讲解脚本（按当前功能）：

1. 0:00–0:40 登录（修复后）→ 首页地图，说明数据来源：LTA 静态站点/线路 + 实时到站 + 历史客流 + 模型评分。
2. 0:40–2:30 输入起终点检索，展示 6 条候选、ETA/客载/体验分；说明推荐模型只评分、不生成候选。
3. 2:30–4:00 选择路线，地图定位与线路详情；说明地图数据量/加载策略。
4. 4:00–7:00 打开 AI，依次演示：推荐路线 → 为什么推荐 → 换一条 → 地图查看；说明证据边界（AI 只解释后端数据，不编造实时信息）。
5. 7:00–8:30 换一个偏好（如“最快/少走路”）说明候选排序变化；注意当前首页普通检索固定 balanced，偏好主要通过 AI 文本表达。
6. 8:30–9:30 展示历史客流/管理端（若账号与修复完成），否则用接口/文档截图替代。
7. 9:30–10:00 总结数据来源、模型边界、已知限制（历史客流为聚合、道路速度采集不完整、AI 会话仅内存）。

## 5. 证据与复现入口

### 5.1 直接复跑

```powershell
cd E:\大学\26小学期\code
# 环境/数据库/账号/数据新鲜度（只读）
uv run --no-sync python docs\答辩前测试与修复\env_snapshot.py

# 真实 HTTP 只读联调（53 项，含推荐与助手；会调用少量 DeepSeek）
uv run --no-sync python docs\答辩前测试与修复\live_api_probe.py

# AI 一致性（3 次模型调用）与 fallback（离线）
uv run --no-sync python docs\答辩前测试与修复\ai_consistency_probe.py
uv run --no-sync python docs\答辩前测试与修复\ai_fallback_probe.py

# 意图矩阵（离线）
uv run --no-sync python docs\答辩前测试与修复\orchestrator_matrix.py

# 登录/注册/收藏/管理员鉴权（SQLite 隔离库，不写共享 MySQL）
uv run --no-sync python docs\答辩前测试与修复\auth_flow_test.py

# 页面真实交互（本机 Chrome；需要先启动 5173；占位 token）
uv run --no-sync python docs\答辩前测试与修复\ui_flow.py
```

> 页面脚本依赖本地 `.venv` 中的 `playwright`（本次为测试安装，未写入项目依赖、未改业务代码），并使用系统 Chrome；没有下载或替换项目依赖。

### 5.2 证据目录

`docs/答辩前测试与修复/evidence/` 下按主题保存：

- 环境/数据库：`runtime-snapshot.json`、`environment.json`（早期）、`smtp-check.json`、`register-email-api.json`
- 后端测试：`pytest-full.txt`、`pytest-async-auto.txt`、`pytest.txt`（早期部分）
- 前端构建/契约：`frontend-build.txt`、`frontend-contract.txt`、`frontend-live-smoke.txt`、`contract.json`
- 真实接口：`live-api.json`、`live-api-summary.json`、`intelligence-api.json`、`openapi-operations.json`、`http-readonly.json`（早期）
- AI：`ai-consistency.json`、`ai-fallback.json`、`orchestrator-matrix.json`、`recommendation-comfort.json`
- 登录/鉴权：`auth-flow.json`
- 页面：`ui-flow.json`、`ui-home-load.json`、`ui-auth-errors.json`、`ui-error-states.json`、`ui-loading.json` 及 `ui-*.png`
- 性能：`perf.json`
- Git：`git-status-initial.txt`、`git-status-final.txt`

所有证据均未记录 API Key、数据库密码、QQ 授权码或完整 `.env`；用户记录只保留了本次模拟测试用户 `diaguser`（SQLite 隔离库），未写入共享 MySQL。

## 6. 边界与未验证

- **未完成真实账号登录**：库里没有账号，SMTP 失败；页面测试用占位 token，只验证了公开数据页面与展示逻辑。
- **未验证个人中心真实数据**：无账号；当前页面在 401/空数据时展示伪数据，已作为 P1-04 记录。
- **未验证管理端页面**：没有 admin 账号；只验证了“passenger 访问 admin 接口 403”和管理员接口在隔离环境可用。
- **未发真实注册邮件**：只验证到 SMTP 登录失败；没有向任何真实邮箱发送验证码。
- **未做生产部署验证**：CORS、HTTPS、反向代理、独立域名下的前端未验证；开发环境依赖 Vite 同源代理。
- **未做压力测试/并发压测**：只做了单用户顺序请求和页面交互。
- **未重训模型、未改模型文件**：推荐分数来自现有模型/服务。
- **未修改共享 `.env`、未写共享 MySQL 业务表**：数据库只读查询；隔离库写入仅用于登录/收藏测试。
- **未提交/推送 Git**：初始和结束时均无已跟踪文件改动；`stash@{0}` 保留未动。

## 7. 变更与保留声明

- 本次只在 `docs/答辩前测试与修复/` 增加文档、诊断脚本、证据和截图；未修改 `backend/`、`frontend/`、`algorithm/`、`database/` 的业务代码。
- 初始 `git status` 与结束一致：只有原有未跟踪文件和本目录；没有已跟踪文件 diff，没有 staged 变更。
- 原工作区 `stash@{0}`（WIP on main）保留未动；没有执行 `git add/commit/push/reset/checkout`。
- 没有删除任何数据、没有重建数据库、没有修改部署、没有修改 `.env`。
