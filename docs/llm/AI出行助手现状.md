# AI 出行助手现状

> 更新时间：2026-12-09  
> 适用范围：首页 `/home` 的 AI 出行助手（正式入口）  
> 状态：可用；路线推荐、解释、换一条、降级链路均已联调  
> 权威性：本文描述当前代码实际行为。历史文档中的旧流程如与本文冲突，以本文和代码为准。

## 1. 一句话结论

AI 出行助手不是“让大模型自己查路线”，而是：

```text
后端规则识别意图和槽位
→ 业务服务取路线、ETA、客载、体验分
→ 整理成受控 evidence JSON
→ DeepSeek 只负责用中文解释和比较
→ 前端按 recommended_route_id 展示同一张卡
```

路线事实由后端业务服务决定，模型只解释，不计算、不编造。

## 2. 正式入口

- 正式入口：首页 `/home` 右下角 AI 浮窗。
- 前端组件：`AiAssistantPanel.vue`、`AiComposer.vue`、`AiMessageList.vue`、`AiRouteCard.vue`。
- 状态层：`useAiTravelConversation.js`。
- 独立 `AiAssistantPage.vue` / `AiAssistantView.vue` 存在，但**未注册路由**，不是正式入口，不应再维护第二套交互。

## 3. 端到端链路

```mermaid
flowchart TD
    A["首页 AI 浮窗"] --> B["useAiTravelConversation.send()"]
    B --> C["POST /api/v1/ai/travel"]
    C --> D["站名解析（可选）"]
    D --> E["RuleBasedTravelOrchestrator.resolve()"]
    E --> F{"action"}
    F -->|"recommend"| G["RecommendationService 按偏好重排"]
    F -->|"explain"| H["按 route_id / 会话快照筛选"]
    F -->|"alternative"| I["排除当前 + 质量过滤轮换"]
    F -->|"answer"| J["使用已有 context / 快照"]
    G --> K["evidence JSON"]
    H --> K
    I --> K
    J --> K
    K --> L["DeepSeekClient.chat()"]
    L -->|"成功"| M["completed"]
    L -->|"失败"| N["本地 fallback / degraded"]
    M --> O["前端按 recommended_route_id 取卡"]
    N --> O
```

## 4. 请求与响应契约

### 4.1 请求

```http
POST /api/v1/ai/travel
```

主要字段：

| 字段 | 说明 |
| --- | --- |
| `question` | 用户问题 |
| `mode` | 可选：`qa / suggest / explain`；不传则由规则推断 |
| `conversation_id` | 多轮会话 ID；首次不传 |
| `start_station_id` / `end_station_id` | 页面当前行程站点 |
| `preference` | `balanced / comfort / fastest / less_walking / less_transfer` |
| `route_id` | 解释/换一条时指定路线 |
| `context` | 页面已有推荐结果，`items` 为路线数组 |

示例：

```json
{
  "question": "从站点59009到59049怎么走，想舒适一点",
  "start_station_id": 59009,
  "end_station_id": 59049,
  "preference": "comfort"
}
```

### 4.2 响应

```json
{
  "answer": "推荐 Bus 852：……",
  "mode": "suggest",
  "status": "completed",
  "missing_fields": [],
  "used_tools": ["eta", "passenger_load_prediction", "travel_experience_evaluate", "recommend_routes", "deepseek"],
  "related_routes": ["最多 6 条路线对象"],
  "recommended_route_id": "graph_(628,)_59009_59049_3",
  "reminders": [],
  "fallback": false,
  "conversation_id": "…",
  "resolved_slots": {
    "action": "recommend",
    "start_station_id": 59009,
    "end_station_id": 59049,
    "preference": "comfort",
    "route_id": null
  }
}
```

关键字段：

- `recommended_route_id`：后端认定的首选路线，前端卡片必须按它取。
- `related_routes`：全部证据路线，最多 6 条，至少包含推荐路线。
- `fallback=true`：模型不可用，使用本地模板。
- `missing_fields`：缺参追问，前端显示“待补充”。

## 5. 意图与槽位

### 5.1 意图优先级

1. 换一条：`换一条 / 换一个 / 另一条 / 其他路线 / 别的路线` → `suggest + alternative`
2. 解释：`为什么 / 解释 / 原因 / 为何` → `explain`
3. 推荐：`推荐 / 怎么走 / 怎么去 / 怎么坐 / 如何去 / 规划 / 方案 / 找 / 查` → `suggest`
4. 其余 → `qa`

规则：

- 显式 `mode` 优先，不被规则覆盖。
- 天气、票价、账号、公告、投诉等非路线词会阻断 `suggest` 推断。
- “查一下天气”不会被误判成路线推荐。

### 5.2 起终点

支持四种来源：

1. 文本站号：`从站点59009到59049`、`去59049怎么走`；
2. 请求体站点 ID：页面当前行程；
3. 会话快照继承：同会话只补一个站点；
4. 自由文本站名：如 `从 Yishun Int 到 Opp Khatib Stn Exit A 怎么走`，通过网关搜索站名并解析为 ID。

站名匹配：

- 唯一匹配 → 直接使用；
- 多个匹配 → 返回候选站名让用户补充；
- 找不到 → 提示检查站名或输入站码。

### 5.3 偏好

| 偏好 | 触发词示例 |
| --- | --- |
| comfort | 不太挤、不挤、不拥挤、宽松、人少、舒适、有座、客流低 |
| fastest | 最快、时间最短、赶时间 |
| less_walking | 少走、少步行 |
| less_transfer | 少换乘、不换乘、直达 |
| balanced | 均衡、综合（避免“综合市场”等地名误判） |

### 5.4 自动升级

起终点都已解析，且满足以下任一条件时，QA 会升级为 `suggest/recommend`：

- 问题文本中出现了站点；
- 出现了偏好词；
- 自由文本站名成对解析成功。

纯 QA（如“下一班车多久到”）即使页面带了行程 ID，也不会被误升级。

## 6. 四种执行策略

### 6.1 `suggest / recommend`

- 缺起点或终点：返回 `needs_clarification`，不调用模型。
- 起终点齐全：调用 `RecommendationService`，按当前偏好重新排序。
- 即使页面带了旧 `context.items`，也会按当前偏好重新评分，避免沿用旧排序。
- 推荐服务业务异常：回退页面 context 或会话快照；都没有才提示稍后重试。

### 6.2 `explain`

- 优先使用会话快照中的 AI 评分结果，而不是页面旧 context；
- 按 `route_id`、`route_index` 或快照 `selected_route_id` 筛出唯一路线；
- 找不到路线：返回 `needs_clarification`，不调用模型。

### 6.3 `alternative`

- 排除当前路线和已经换过的路线；
- 过滤：
  - `predicted_eta_minutes > 20` 的候选；
  - `experience_score < 最佳分 - 8` 的候选；
- 在合格候选中按体验分、等车时间、`route_id` 稳定选择；
- 没有合格候选：返回固定文案“没有更合适的备选路线”，不重复当前路线。
- 冷启动/后端重启无快照时，把页面 context 第一条当作当前路线排除。

### 6.4 `qa`

- 有 context 或会话快照：基于已有路线数据回答；
- 没有任何可核验数据：返回追问，不调用模型；
- 当前不接 FAQ / RAG，因此票价、规则、失物等通用问题不在能力范围内。

## 7. 证据、模型与一致性

### 7.1 evidence

每次调用模型前，后端整理：

- 路线名、上下车站；
- ETA、客载等级、`load_score`；
- 步行时间、换乘次数、总时间；
- 体验分、推荐类型、reason；
- 数据口径：客载是预测、历史客流是聚合、交通可能滞后；
- `recommended_route_id` 和“首选路线”约束。

### 7.2 Prompt 硬约束

- 只使用 evidence，不编造线路、站点、ETA、客载、天气；
- ETA、客载、体验分只能解释，不能重算；
- 除非用户明确要求比较，必须主推 `evidence.routes[0]`，回答第一句先点名该线路；
- 多条路线客载相同，明确说“客载数据相同”，不编造差异；
- 中文、简洁，建议 180 字以内。

### 7.3 一致性

```text
recommended_route_id = routes[0].route_id
related_routes <= 6
前端按 recommended_route_id 取卡
explain / 换一条 / 地图查看使用 currentRoute
fallback 也按 recommended_route_id 生成
```

这保证了回答、卡片、解释、地图查看指的是同一条路线。

## 8. 前端交互

发送时：

- 带上 `conversation_id`；
- 带上页面当前起终点 ID；
- 带上 `rawRoutes` 前 10 条作为 context；
- 首轮或文本明确偏好时发送 `preference`；
- “为什么推荐”“换一条”等追问不发送 preference，由后端继承会话偏好；
- 只有用户明确说“均衡/综合”才发送 balanced。

按钮：

- **为什么推荐**：用 `currentRoute.routeId` 发 explain；
- **换一条**：用当前卡片 `routeId` 发 alternative；
- **地图查看**：把当前卡片路线交给地图聚焦/详情；
- **新建对话**：清空会话 ID、当前卡片和状态。

响应状态：

- `completed`：正常展示；
- `needs_clarification`：展示待补充字段；
- `degraded`：展示本地答案 + 统一提醒。

## 9. 会话与存储边界

- 会话快照保存在后端进程内 LRU，最多 500 个会话；
- 保存路线、起终点、偏好、当前选中路线、已换过的路线；
- 重启后端或多进程部署会丢失；
- 当前没有 Redis、没有数据库会话表；
- 这是已知边界，不在答辩前做迁移。

## 10. 当前能力清单

### 能做

- 按站号/站名查询起终点路线；
- 按舒适、最快、少走路、少换乘、综合偏好推荐；
- 多轮“推荐 → 为什么 → 换一条”；
- 解释指定路线；
- 换一条时过滤明显劣质候选；
- 模型失败时本地降级；
- 回答、卡片、解释、地图使用同一路线。

### 不能做

- 不回答票价、支付、失物、运营规则等 FAQ（无 RAG/知识库）；
- 不按线路/站点实时查“下一班车”，只基于已有推荐 context/快照；
- 不做个性化历史 rerank（尚未接入）；
- 不结合天气模块（天气已独立上线，AI evidence 尚未接入）；
- 不支持“比较 852 和 854”的结构化逐项对比（只能模型自由比较）；
- 不支持流式输出、Markdown 富文本、消息反馈/埋点；
- 会话不跨进程/重启持久化。

## 11. 降级与错误

| 场景 | 行为 |
| --- | --- |
| 缺起点/终点 | `needs_clarification`，不调用模型 |
| 缺 context 的 QA | 追问，不调用模型 |
| 推荐服务无路线 | 提示更换起终点/稍后重试 |
| DeepSeek 未配置/超时/HTTP 错误 | `degraded`，本地模板答案 |
| 模型返回空 | 使用 fallback，提醒“AI 服务暂不可用，已使用本地结果” |
| 换一条无合格候选 | “没有更合适的备选路线” |

## 12. 测试与证据

当前 main 验证：

- `pytest backend/tests/test_ai_api.py backend/tests/test_ai_service.py -q` → **42 passed**
- `orchestrator_matrix.py` → **20/20 passed**
- `ai_consistency_probe.py` → `passed=true`
- `ai_fallback_probe.py` → `passed=true`
- 真实接口：suggest/explain 均指向 Bus 852，换一条为 Bus 854（过滤 38.8 分钟的 Bus 853）
- 页面走查：请求 `preference=comfort`，回答/卡片 Bus 852，解释 Bus 852，换一条 Bus 854

证据：

- [ai-consistency.json](../答辩前测试与修复/evidence/ai-consistency.json)
- [ai-fallback.json](../答辩前测试与修复/evidence/ai-fallback.json)
- [orchestrator-matrix.json](../答辩前测试与修复/evidence/orchestrator-matrix.json)
- [ui-flow.json](../答辩前测试与修复/evidence/ui-flow.json)

## 13. 已知问题与改进优先级

| 优先级 | 问题 | 建议 |
| --- | --- | --- |
| P0 | 通用公交问题无答案 | 补 FAQ/规则知识（仅文档类，不进实时数据） |
| P0 | 无上下文追问太泛 | 改成“哪一站/哪条线”的选项式追问 |
| P1 | 比较意图无结构 | 识别 compare，输出逐项对比 |
| P1 | 无个性化 | 读取现有 `user_query_history` 做轻量 rerank |
| P1 | 不结合天气 | 把天气摘要加入 evidence |
| P2 | 无流式/Markdown/反馈 | 答辩后做，不影响主链路 |
| P2 | 会话仅内存 | 多进程/重启前迁移 Redis |

## 14. 关键文件

- 意图与槽位：[orchestration.py](../../backend/app/services/ai_service/orchestration.py)
- 主流程：[service.py](../../backend/app/services/ai_service/service.py)
- 站名解析：[station_resolution.py](../../backend/app/services/ai_service/station_resolution.py)
- Prompt：[travel_assistant.py](../../llm/prompts/travel_assistant.py)
- 请求/响应契约：[ai_travel.py](../../backend/app/schemas/ai_travel.py)
- AI 路由：[router.py](../../backend/app/api/v1/ai/router.py)
- 前端对话：[useAiTravelConversation.js](../../frontend/src/modules/ai-assistant/composables/useAiTravelConversation.js)
- 前端面板：[AiAssistantPanel.vue](../../frontend/src/modules/ai-assistant/components/AiAssistantPanel.vue)
- 首页接入：[HomePage.vue](../../frontend/src/modules/home/components/HomePage.vue)

## 15. 答辩口径

建议这样介绍：

> AI 助手不直接连接数据库，也不让大模型计算路线。后端先用推荐服务、ETA、客载和体验分生成候选路线和证据，再把结构化证据交给 DeepSeek 做中文解释。模型只解释证据，不编造实时数据；如果模型不可用，后端会返回本地模板答案。回答、卡片、解释和地图查看都按同一个 `recommended_route_id` 对齐，避免“回答说一条、卡片显示另一条”。

当前演示建议：

- 先完成起终点检索，再打开 AI；
- 演示“哪条最快 / 不太挤 → 为什么 → 换一条 → 地图查看”；
- 不现场问票价、规则、失物等 FAQ；
- 如果被问到限制，明确说“当前是路线助手，不是通用公交知识库；个性化与 FAQ 是下一阶段”。
