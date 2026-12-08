# BusMind 新 ECS 数据库恢复

更新：2026-12-07（Asia/Shanghai）。Linux MySQL 已恢复，正式后端已连接新库，核心真实 HTTP、模型评分、助手调用、实时同步及实例外备份/隔离恢复验证全部通过。最终结果与未恢复项见 [数据库恢复最终报告](ecs-database-recovery-report.md)。以下保留阶段执行记录，不以历史“待处理”描述覆盖最终验收结果。

## 边界

- 目标 ECS：**47.94.184.66**，实例 `i-2zeii4g70dl9wqchaem0`，显示名 `iZ0dl9wqchaem0Z`；2 核 4 GB。用户已明确确认原 `47.94.18.66` 为笔误。现系统已实际核实为 Ubuntu 26.04.1 LTS，先前 Windows Server 2022 版本记录保留在阶段文档中。
- 旧服务器不作为恢复来源。不新增资源、不扩大费用、不删除旧资源。
- 保留开始时的全部未提交修改，不重训模型，不输出或复制共享 `.env` 到报告。
- 未确认系统盘数据并取得用户明确确认前，不重装系统。
- MySQL 只绑定 127.0.0.1:3306；公网安全组和防火墙不放行 3306。

## 分阶段计划与状态

| 阶段 | 状态 | 验收与下一步 |
| --- | --- | --- |
| 1 项目与服务器核实 | 已完成 | Ubuntu 26.04.1 LTS 已实际登录核实；VNC 指纹与 SSH 一致；RSA 密钥登录成功 |
| 2 MySQL 部署 | 已完成 | MySQL 8.4.13，15 表 2 视图，应用账号仅 4 项数据权限，3306 仅回环监听，服务自动启动 |
| 3 真实数据采集 | 必要数据已采集，路况局部覆盖 | 三类静态全量、202608/09/10 站点客流、202609/10 OD、20 站到站响应、5,000 条道路速度；全岛路况采集中途网络失败 |
| 4 清洗与导入 | 已完成 | Linux 还原已核对全部原始导入行数；实时同步运行后最终备份 677,430 行 |
| 5 隧道与后端 | 已完成 | 正式 3307 隧道与 8001 后端已连接 Linux 新库；隔离验证通过后更新共享配置，再次真实验证通过 |
| 6 真实接口与模型 | 已完成 | 站点、线路、6 条候选与评分、助手工具及 DeepSeek 均 HTTP 200；7 项针对性回归测试通过；模型产物未变 |
| 7 备份和报告 | 已完成 | Linux 最终备份已下载本机，双 SHA256/gzip CRC/15 表与独立视图恢复验证通过；最终报告已交付 |

## 初始与阶段检查记录（保留历史状态）

- 本地 `training-server-backend` 别名仍指旧地址，未修改、未连接旧主机。
- 新 ECS 使用已有私钥和 Administrator 做非交互只读 SSH 尝试，22 端口连接超时，未进入认证；不能据此确认账户、密钥是否匹配或 OS。
- 本地没有现成 raw/processed 业务快照；已有 algorithm/dataset/features/features.csv 与 linear/xgboost/tabpfn 产物。
- 项目虚拟环境缺 pandas、xgboost；系统 Python 有 pandas。尚未更改共享依赖或 `.env`。
- README 引用的 tools/validate_processed_data.py 缺失；现有 importer dry-run 仅数行，正式导入为按唯一键 upsert，缺失文件会跳过，无 DELETE/TRUNCATE。
- schema 含 DROP/CREATE VIEW、关闭外键检查：只在确认的新空库初始化；不要对未知已有库直接执行。
- 新 ECS 的 22/3389/3306 TCP 探测均超时；这是客户端可达性结果，不能证明服务未安装或防火墙配置正确。
- importer dry-run 已修复：必需文件缺失、无表头、缺字段均失败；局部导入显式指定 --tables。临时隔离测试验证了缺字段拒绝、合法字段接受和 upsert SQL；测试样例未导入业务数据。
- 新增 tools/validate_processed_data.py，检查所有导入字段、核心非空、关键唯一键、站点坐标和主要父子引用；已用最终合并结果实际运行通过，issues=0。

## 仍需用户完成的外部步骤

### SSH 公钥授权（已完成，以下保留过程记录）

用户已执行安装脚本并提供 `BUSMIND_SSH_KEY_READY` 截图，专用密钥实际登录成功，hostname 与预期一致。随后核实了 Windows、安装 MySQL、导入并备份。之后用户更换 Linux，已用独立 RSA 密钥完成登录和恢复；不再要求重复授权 Windows 公钥。

- 目标 IP 已纠正为 `47.94.184.66`。Workbench 页面也显示这个地址，用户已明确确认。下文涉及 `47.94.18.66` 的超时检查均为历史误地址记录，不能用于判断新 ECS 的防火墙或安全组状态。
- 用户已放行 `120.244.110.47/32 → TCP 22`，3306 未开放。对正确 IP 的 SSH 检查返回 `Permission denied (publickey,password,keyboard-interactive)`；网络和 SSH 握手已通过，当前不是端口超时，不需要继续扩大来源或关闭防火墙。
- 已尝试默认本机 SSH 身份，以及显式使用旧项目 `id_ed25519_training_server_backend`；两者均未通过新实例认证。未发送密码，未修改服务器。
- 已生成独立 Ed25519 密钥，私钥只允许当前本机账户访问；初始存放于项目忽略目录，随后按用户要求迁至个人 `C:\Users\18170\.ssh`，项目原件已在验证后移除。密钥内容不进入本文或日志。
- 可直接运行的公钥安装脚本：`database/recovery-local/enable-busmind-ssh-key.ps1`。用户在确认目标实例的 Workbench 管理员 PowerShell 中复制运行完整内容；不要在本机执行该安装脚本。成功标记为 `BUSMIND_SSH_KEY_READY`。
- 安装脚本只含公钥，检查 Windows Server、管理员身份和默认 OpenSSH 管理员公钥配置；保留已有授权行、备份已有授权文件和 ACL，将授权文件权限限定为 SYSTEM/Administrators。不修改 sshd 配置或防火墙，不重启服务器，也不安装 MySQL。使用标准管理员公钥位置依据 [微软说明](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_keymanagement)。
- 可复用的无密钥内容模板为 `tools/dev/authorize-ecs-public-key.ps1`。Windows 历史 SSH 配置现位于个人 `C:\Users\18170\.ssh\config_busmind_windows_legacy`；现用 Linux 配置为同目录 `config_busmind`。

```powershell
ssh -F "$env:USERPROFILE\.ssh\config_busmind_windows_legacy" busmind-new-ecs hostname
```

### 历史连接排查记录（目标地址纠正前）

在阿里云控制台核实系统、远程连接登录身份、SSH 服务和端口；安全组只对当前客户端 IP 放行 SSH。不要发送密码/私钥。若需重装，先检查系统盘数据，再单独确认。

用户确认其成功登录方式为阿里云网页 Workbench SSH，不是本机公网 SSH，且 3306 未开放。工具曾从代理 HTTPS 测得 `35.89.193.218`，该值不能证明本机 SSH 出口，相应安全组变更建议已撤回。随后使用 ProxyHandler({}) 绕过代理，对国内地址服务实际确认本机直连公网 IPv4 为 `120.244.110.47`，已请用户仅为该 /32 放行 TCP 22；3306 不开放。

已只读确认现有 Workbench 窗口存在，没有通过该窗口执行远程命令或修改云设置。仍未登录核实 MySQL 状态，也未对服务器执行安装或建库。

2026-12-07 21:08（Asia/Shanghai）继续执行时复测：本机绕过代理的直连 IPv4 仍为 `120.244.110.47`；对 `47.94.18.66:22` 的非交互 SSH 再次连接超时，尚未进入主机密钥或登录认证阶段。当前仍需完成前述精确来源规则后再核实；没有证据表明安全组已修改，也不能确认唯一原因一定是安全组。此轮未取得新的部署进展，goal 保持 active，未将本地 CSV、模型预测或命令模板计作云端恢复完成。

后续自动继续时再次只读复测 SSH，仍在 TCP 22 阶段超时；同一阻塞已跨原始执行和两轮继续重复出现。可独立完成的数据采集、清洗、预检与模型复用已有本地证据；其余建库、导入、后端联调和真实数据库备份均需要服务器连接。goal 工具已将状态设为 blocked，未标记完成。此阶段不是运行中的任务等待，不进行无限重试；待用户确认完成本机来源规则并要求继续后重新连接核实。如继续使用该网络，先仅为 `120.244.110.47/32` 放行 TCP 22，3306 保持不开放；如网络已变化，重新核实来源地址。

可在新 ECS 控制台 PowerShell 执行 `tools/dev/inspect-new-ecs.ps1` 的只读检查，获取 OS、OpenSSH 状态、监听端口、MySQL 服务和磁盘容量。脚本不安装、不启动服务、不改防火墙；磁盘容量信息不能代替系统盘文件保留检查。

## 模型复用验证

- 2026-12-07：系统 Python 的 linear 预测通过，使用已有 features.csv 第一个候选组，两条评分 69.09、68.51，无 warning。
- 同日：项目 `.venv` 安装缺失的 pandas/xgboost 后，现有五个 XGBoost 评分头加载并预测通过，两条综合评分 84.37、72.08，无 warning。没有训练或更改模型产物。
- 两次验证为离线模型真实预测，不能替代新库候选生成和 HTTP 接口端到端验收。
- 仅调整本地虚拟环境；未更改现有 pyproject.toml/uv.lock 工作内容；pandas 对齐仓库的 >=2,<3 范围。
- 同一项目虚拟环境内的两种模型结果、依赖版本和原有模型文件 SHA256 已保存 `data/processed/recovery-20261207/model_verification.json`，包含评分范围与非空断言。

## 兼容性来源

MySQL 官方 [支持平台](https://www.mysql.com/support/supportedplatforms/database.html) 包含 Windows Server 2022，官方提供 [MySQL 8.4 Windows 安装说明](https://dev.mysql.com/doc/refman/8.4/en/windows-installation.html)。因此当前没有必须重装 Linux 的证据；先核实系统后部署兼容版本。

## 数据采集记录

2026-12-07 实际请求确认现有 LTA 密钥有效，原始数据保存到 `data/raw/lta/recovery-20261207/` 和独立的 `data/raw/lta/recovery-20261207-august-probe/`。逐项采集时间与结果见 recovery_manifest.json；最终全部原始文件和输出 CSV 的校验和另见 processed 目录 preflight_verification.json。其中原始月度响应可能含短期签名下载链接，不复制到报告。此前沙箱内网络失败不作为密钥无效证据。

可重复运行的独立采集入口：

```powershell
.\.venv\Scripts\python.exe data/raw/collect_scripts/collect_recovery_snapshot.py --raw-dir data/raw/lta/NEW_UNIQUE_RUN --months 202611 202610 202609 202605 --max-stops 20
```

每次使用新的目录以保存采集证据。月份是否可用以实测返回为准，不能把不可用月份的客流补造为真实数据。

静态采集及清洗已得到 5,210 个站点、805 条线路方向记录、26,972 条站序。输出在 `data/processed/recovery-20261207/`；静态三表 dry-run 通过，无主键重复，站序站点引用缺失数为 0。尚未写入任何新库。

最终本地清洗结果：

| 导入表 | 行数 |
| --- | ---: |
| bus_station | 5,210 |
| bus_line | 805 |
| line_station | 26,972 |
| bus_vehicle | 771 |
| lta_bus_arrival | 839 |
| bus_eta_status | 839 |
| bus_load_status | 839 |
| passenger_flow_trend | 609,745 |
| map_road_segment | 26,170 |
| traffic_speed_bands | 5,000 |

全量 CSV 字段 dry-run 与离线数据校验均通过；没有接触数据库。证据为 `data/processed/recovery-20261207/preflight_verification.json`，包括各月行数、20 个站点的原始响应计数、源文件及输出校验和。

202608/202609/202610 清洗后客流分别为 203,373 / 202,828 / 203,544 行。10 月原始 203,649 行中剔除站点/小时无效 11 行、当前站点表不存在的站点记录 94 行；其他月份也按当前站点集过滤，原始历史记录仍保留在 ZIP。动态到站过滤 ETA 不在 0..120 分钟的 25 行，剩余 839 行。站点 77009 初次 TLS 请求失败，单独重试成功；两次过程均保留记录。

全岛道路速度采集因网络错误失败，未宣称完成。随后 `collect_recovery_traffic.py --max-pages 10` 保存 10 页真实响应和 5,000 条道路记录，原始快照含 `collection_complete=false`，仅为局部道路覆盖，时间见 snapshot 的 started/finished 字段。不能视为全岛完整或长时间同步快照。

重建及校验命令（仅本地，不连接数据库）：

```powershell
.\.venv\Scripts\python.exe tools/build_recovery_data.py --raw-dir data/raw/lta/recovery-20261207 --history-raw-dir data/raw/lta/recovery-20261207-august-probe --processed-dir data/processed/recovery-20261207
```

202610 站点客流原始 ZIP：1,800,049 字节，SHA256 `2a1baf567f1a0fa713535567e51c646a77b5981b49acf3cb6a369637d3d63368`；ZIP 校验通过，内部 YEAR_MONTH=2026-10、203,649 行。202611 两个客流接口均实测 HTTP 404，表示本次请求不可用，不宣称永久不可恢复。

LTA [官方 API 指南](https://datamall.lta.gov.sg/content/dam/datamall/datasets/LTA_DataMall_API_User_Guide.pdf) 说明月度客流通常在每月 10 日前生成上月数据，查询窗口有限；实际可用月份仍以本次探测为准。

### 数据含义和限制

- 客流源是“月份 + 工作日/周末类型 + 小时”的聚合，不是逐日现场观测；清洗脚本用月初日期承载小时索引，不能解释成月初当天真实客流。
- ETA/Load 原始字段来自真实 LTA 请求。现有清洗脚本将 SEA/SDA/LSD 映射为负载比例、按车型容量估算 onboard_count，并派生/补缺 speed_kph；这些是规则估计，不是实测人数、额定容量或实测速率。
- map_road_segment 的 ride_time_minutes 使用 18 km/h 规则估算，delay_minutes 默认 0，缺失历史客流可能补 0；这些不能作为真实路段延误/客流已恢复的证据。
- 一轮实时快照只能证明采集可用，不能替代持续刷新。后端连接新库后需验证调度器更新和时间新鲜度；接口不得将陈旧快照描述成当前实况。

## 新库验收步骤（已实际执行，证据见最终报告）

1. 运维连接记录 `SELECT @@version, @@server_uuid, @@hostname, @@port`；核对新 ECS 身份并确认 MySQL 仅监听回环地址。先确认目标库为空，再初始化原有 schema。
2. 使用应用账号验证 `SELECT 1` 和核心表行数，`SHOW GRANTS` 确认没有全局权限、DDL、FILE 或 GRANT OPTION；导入后验证外键、唯一键及时间范围。
3. 先使用独立隧道 13307 与进程级 DATABASE_URL 覆盖启动隔离后端，禁止提前更改共享 `.env`；确认后台刷新器只连接新库。
4. 实际 HTTP 请求：`GET /api/v1/stations?limit=2`、`GET /api/v1/lines?limit=2`、`POST /api/v1/recommend-routes`。推荐请求的 start_station_id/end_station_id 从新库同一线路前后两个不同站点选择，断言候选非空、路线可追溯、评分有限且在 0..100。
5. `POST /api/v1/ai/travel` 发送受控公交业务问题与相同起终点，核对返回 used_tools、业务数据引用及服务日志，不能把泛化文本或降级回答当成业务工具调用通过。只保存脱敏验收摘要。
6. 上述实际验证完成后，安全地更新正式共享数据库连接，并以正式启动方式重新核验；最后执行本地备份与隔离恢复演练。

验证后的本机后端启动方式（项目根目录，先建立正式 SSH 隧道）：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001
```

注意普通 `uv sync` 只安装基础依赖，可能移除算法可选包；如重建环境，依赖声明中的算法组为 `uv sync --extra algorithm`。当前仅安装缺失依赖以保护已有工作，未重新同步整个环境。

## 当前验收矩阵

| 完成标准 | 已完成/已验证 | 状态 |
| --- | --- | --- |
| 核心表结构和可用业务数据 | Linux MySQL 15 表 2 视图与真实 LTA 数据，最终备份 677,430 行 | 已通过 |
| 本机后端连接新库及核心请求 | 正式端口实际 HTTP，UUID 与 Linux 新库一致 | 已通过 |
| 现有模型加载和预测 | linear/XGBoost 离线通过，6 条真实新库候选模型评分通过，产物未改 | 已通过 |
| 本地数据库备份与恢复说明 | 实例外 SQL gzip、双哈希、隔离恢复/视图验证、恢复命令与启动说明 | 已通过 |
| 最终报告 | ecs-database-recovery-report.md，明确已完成、已验证、未恢复与数据限制 | 已交付 |

历史用户账号、验证码、查询历史等无法从 LTA 重建；旧库按不可用处理，不能声称这些数据已恢复，也不创建冒充历史用户的种子数据。

## 历史 Windows 阶段命令模板

以下仅保留原阶段模板；现用 Linux 启动、备份和恢复命令以最终报告为准。

确认远端身份后建立独立隧道（SSH_HOST 为已验证的新别名）：

```powershell
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -L 127.0.0.1:13307:127.0.0.1:3306 SSH_HOST
```

初始化前由运维创建数据库与 localhost 应用账号；密码交互输入，不写进命令、报告或 shell 历史。应用账号不能执行 DDL/GRANT/FILE。

```text
mysql --host=127.0.0.1 --port=13307 --user=OPERATOR --password
SOURCE database/schema/init_busmind.sql;
```

备份只在新库与接口验证完成后执行，输出到被 git 忽略的 database/backup/，Windows 使用 result-file 避免 shell 重定向编码问题：

```powershell
mysqldump --host=127.0.0.1 --port=13307 --user=BACKUP_OPERATOR --password --single-transaction --routines --events --triggers --no-tablespaces --set-gtid-purged=OFF --result-file=database/backup/busmind.sql busmind
Get-FileHash database/backup/busmind.sql -Algorithm SHA256
mysql --host=127.0.0.1 --port=13307 --user=OPERATOR --password busmind
# 在 mysql 客户端内执行 SOURCE database/backup/busmind.sql;
```

恢复时先创建空的 utf8mb4 数据库；备份不提交、不贴入报告。当前已生成并验证 Linux 最终本机备份，真实路径、哈希、大小和隔离恢复结果见最终报告；此处不再表示待执行状态。
