# BusMind 数据库恢复最终报告

日期：2026-12-07，时间口径 Asia/Shanghai。目标为现有 ECS `i-2zeii4g70dl9wqchaem0`（`iZ0dl9wqchaem0Z`），**公网 IP 47.94.184.66**；原任务中的 `47.94.18.66` 已由用户确认为笔误。

## 已完成

- 实际 SSH 登录并核实 Ubuntu **26.04.1 LTS**。用户在控制台将原 Windows Server 更换为 Linux；本次工具没有代为重装，没有新建实例、扩容磁盘或开通付费服务。用户快照的可用状态未独立核实，数据迁移使用已下载并校验的逻辑备份完成。
- 安装 Ubuntu 已签名软件源的 **MySQL 8.4.13-0ubuntu0.26.04.2**。服务 `mysql` 已启用开机启动；数据目录 `/var/lib/mysql`；恢复配置 `/etc/mysql/mysql.conf.d/zz-busmind.cnf`。
- 复用原 schema，经本机备份恢复 15 张基础表、2 个视图。Linux 数据库 UUID 为 `4f5404a0-f248-11f1-8520-00163e32bb29`。
- MySQL 仅监听 **127.0.0.1:3306**，MySQL X 端口关闭；没有开放公网 3306。应用账号 `busmind_app@127.0.0.1` 仅有 busmind 库 SELECT/INSERT/UPDATE/DELETE，没有全局业务权限、DDL 或授权权限。
- 正式链路已切换为 **本机后端 8001 → 本机 SSH 隧道 3307 → ECS 回环 MySQL 3306**。共享 `.env` 的数据库连接在隔离验证通过后才更新，并使用内存缓存消除旧缓存服务依赖。其他共享配置值保留，旧文件以机器级 DPAPI 加密保存在本机受限目录，不记录其内容。
- 恢复实施期间保留开始时所有未提交修改，没有重置工作区，没有重训模型。版本提交单独整理恢复脚本、文档及必要修复，凭据、原始数据和备份仅保存在本机。

## 已验证：真实接口与模型

### 合并前按 main 基线复核

按用户后续要求，以远端 main `1a741907a4534591e449995a1fa67467869cd89d` 为基线。数据库恢复之前已有的推荐并发、站点缓存、LTA 代理与超时、前端请求取消和超时等未提交修改已退出当前工作区；恢复和 SSH 迁移的必要修复继续保留在 PR #47。14 个本地文件（含原先被 skip-worktree 隐藏的统一启动脚本）先逐文件备份并核验 SHA256，备份位于被 Git 忽略的 `database/recovery-local/pre-main-alignment-20261207-234552/`，可检查 `manifest.json` 和 `tracked-changes.patch`。临时探查文件和文档附件仍保留在本机。

以该基线运行的后端回归测试 **16 passed**；前端 `npm run build` 通过，有构建包体积提示。前端业务代码与 main 一致。主分支自带 `npm run test:api-contract` 失败：契约有 75 个操作，测试仍断言 72；进一步检查还有页面调用映射不一致，实际后端 OpenAPI 总计 79 个操作。这些是基线已有问题，本次没有通过改小校验范围或修改前端业务代码消除失败，不将该测试计为通过。

正式后端已使用当前分支代码重新启动；真实请求健康、站点、线路、候选与评分、助手业务工具全部 HTTP 200，数据库身份检查通过。证据保存在本机 `data/processed/recovery-20261207/http-verification-main-aligned.json`。GitHub 已确认 PR #47 与上述 main 无合并冲突；测试失败记录与合并冲突是分别核查的结果。

正式后端的验证发生于 2026-12-07 22:31:51 起，全部通过真实 HTTP 请求，目标数据库 UUID 与上述 Linux 实例一致。备份维护后又实际复核健康、站点、线路及正式数据库连接。

| 检查 | 实际结果 |
| --- | --- |
| 数据库连接与权限 | 新库 UUID、主机、库名一致；应用权限检查通过 |
| GET / | HTTP 200，status=ok |
| GET /api/v1/stations?limit=2 | HTTP 200，返回真实站点；ID 与新库一致 |
| GET /api/v1/lines?limit=2 | HTTP 200，返回真实线路；ID 与新库一致 |
| POST /api/v1/recommend-routes | HTTP 200；实际请求 59009 → 59049，生成 6 条候选；线路与站点可追溯到新库 |
| 推荐模型实际评分 | 日志确认 6 条候选均经模型评分；正式返回分数 86.9、85.9、85.9、85.4、82.9、79.4 |
| POST /api/v1/ai/travel | HTTP 200；5 条相关路线；调用 eta、passenger_load_prediction、travel_experience_evaluate、recommend_routes、deepseek；completed，fallback=false |
| 实时刷新 | 实际 LTA 响应已同步入库，观察到一次 20 个任务中处理 14、跳过 6；空响应允许跳过，不伪造车辆 |
| 模型复用 | 默认 linear 及已有 XGBoost 均加载预测成功；7 个原始模型 JSON 产物 SHA256 未改变，没有训练 |
| 回归与语法 | 7 项针对性并发/缓存测试通过；变更的 Python/PowerShell 语法及 git diff --check 通过 |

联调发现并修复两个现有执行问题：同步 SQLAlchemy 会话被多个线程并发使用导致协议包错误；服务级缓存被列表覆盖导致同步器跳过真实响应。修复覆盖全部会话查询（包括缓存命中中的线路查询），保留后台线程运行以免阻塞事件循环，并补充取消等待时的锁回归检查。

可检查的本地证据（均不包含共享配置或凭据值）：

- `data/processed/recovery-20261207/http-verification-linux.json`：隔离后端 HTTP 验证。
- `data/processed/recovery-20261207/http-verification-formal.json`：正式 8001 后端真实请求、候选和评分。
- `data/processed/recovery-20261207/model_verification.json`：既有模型离线加载预测及产物校验和。
- `data/processed/recovery-20261207/model-integration-verification.json`：真实模型调用日志摘要与产物未变检查。
- `data/processed/recovery-20261207/post-backup-verification.json`：备份后正式连接、HTTP、权限与监听复核。

## 数据来源、数量及时间

所有恢复业务数据来自 LTA DataMall 实际请求，本机保留原始响应/ZIP、清洗 CSV 和校验和。静态采集始于 2026-12-07 20:36；到站初始采样及重试见 raw 元数据；正式联调已验证 22:31 的实时到站写入，后端运行时继续每 60 秒刷新热门站点。

- 原始数据：`data/raw/lta/recovery-20261207/`、`data/raw/lta/recovery-20261207-august-probe/`。
- 清洗与原始文件校验和：`data/processed/recovery-20261207/preflight_verification.json`。
- 历史站点客流可获取月份：202608、202609、202610；202609、202610 的 OD ZIP 也已下载保留。

最终备份时间为 **2026-12-07 22:34:55 +08:00**，15 张基础表合计 **677,430 行**：

| 表 | 备份时行数 |
| --- | ---: |
| bus_station | 5,210 |
| bus_line（含方向） | 805 |
| line_station | 26,972 |
| bus_vehicle | 804 |
| bus_eta_status | 908 |
| bus_load_status | 908 |
| passenger_flow_trend | 609,745 |
| map_road_segment | 26,170 |
| lta_bus_arrival | 908 |
| traffic_speed_bands | 5,000 |

其余 5 张业务表为空。动态表会随真实刷新增长，运行中行数可以超过本次备份；多表派生记录合计不等于独立公交事件数。

## 实例之外的最终数据库备份与恢复演练

- 本机压缩 SQL：`E:\大学\26小学期\code\database\backup\busmind-linux-20261207-223402.sql.gz`。
- 本机清单：`database/backup/manifest-linux-final.json`。
- 本机复核证据：`database/backup/local-verification-linux-final.json`。
- ECS 副本：`/opt/busmind-recovery/backup/busmind-linux-20261207-223402.sql.gz`。
- 压缩大小 **10,954,509 字节**；SQL 大小 **101,439,127 字节**。
- gzip SHA256：`b3d31c02be366bedc6d629d09be675cbc692f80c2110c32d0ec2f01b2b20d5e0`。
- SQL SHA256：`7413b7155a8cd1f6ebe5686cbb3d020de0d993e3a1bcda7d444066d3fe00d918`。

使用 mysqldump 单事务导出 schema、数据、视图、触发器、例程与事件，再 gzip 压缩。已在 Linux 隔离库真正恢复：15 张表行数一致、客流总量一致；两个视图重定向到隔离库自身的表，确认不会误读原库。完成后仅清理脚本新建的验证库，原 busmind 库未删除。下载后又校验压缩 SHA256、gzip CRC 和解压后 SQL SHA256，均通过。

Windows 重装前的独立 SQL 备份和用户目录压缩件仍保留在本机，没有用新的 Linux 备份覆盖。

## 日常启动与停止

当前正式后端和回环 SSH 隧道已运行。下次在项目根目录执行：

```powershell
# 窗口一，保持运行
.\tools\dev\start-db-tunnel.ps1

# 窗口二，保持运行
.\tools\dev\start-backend.ps1
```

前端需要一起启动时可使用 `.\tools\dev\start-all-dev.ps1`；它安装算法可选依赖并打开开发窗口。本次验收覆盖后端接口，不将未启动的前端页面算作已验证。

普通手动窗口用 Ctrl+C 停止。本任务后台后端可用 `tools/dev/stop-recovery-backend.ps1 -Mode formal` 停止；脚本只接受本任务记录且命令匹配的进程树。不要并行启动第二个占用 8001/3307 的实例。

SSH 文件已迁至个人 `C:\Users\18170\.ssh`：Linux 配置 `config_busmind`、RSA 私钥 `id_rsa_busmind_linux.key`、主机记录 `known_hosts_busmind_linux`。个人 `config` 通过 Include 加载 BusMind 配置，原有其他 SSH 条目保留并备份。Windows 历史配置单独保存在 `config_busmind_windows_legacy`。经 VNC 核实的 Linux 主机指纹继续严格校验；项目中原 SSH 私钥/配置在验证迁移成功后移除。数据库备份、共享 `.env` 及本机数据库凭据仍按原约定保护，不随项目打包分享。

## 恢复命令

以下是在已确认的**新空库环境**中恢复，不直接覆盖正在使用的 busmind 库。先按清单验证备份 SHA256；Windows 本机可用 `Get-FileHash`，上传后在 Linux 执行：

```bash
backup=/opt/busmind-recovery/backup/busmind-linux-20261207-223402.sql.gz
gzip -t "$backup" &&
sudo mysql --protocol=socket -e 'CREATE DATABASE busmind CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;' &&
gzip -dc "$backup" | sudo mysql --protocol=socket --binary-mode=1 --default-character-set=utf8mb4 busmind
```

如果 CREATE DATABASE 因库已存在而失败，后续导入不会执行，先检查目标，不能盲目删除运行库。

业务库逻辑备份不含 mysql 系统账号。将本机受保护的 `database/recovery-local/app-credentials.json` 经 SSH 上传到新服务器 root 私有目录，连同 `database/deploy/create-linux-app-account.py` 上传后，以 root 执行：

```bash
python3 /opt/busmind-recovery/create-linux-app-account.py /opt/busmind-recovery/secrets/app-credentials.json
```

脚本拒绝修改已存在账号，只创建受限应用账号，密码通过本机 socket 的标准输入传给 mysql，不出现在参数或日志中。最后按 manifest 复核全部行数与客流合计，并重新做 HTTP 验收。新建数据目录后 UUID 会变化，应先通过已验证的 SSH 核对身份，再更新本地验证器的预期 UUID，不能跳过校验。

## 未恢复及限制

- 旧库不可访问，历史用户账号、邮箱验证码、用户查询记录未恢复；POI 和旧预测结果为空，没有创建伪造用户或假业务记录。
- 202611、202605 历史客流接口在本次探测返回 404，没有补造对应月份，也不宣称永久不可获取。
- 道路速度本次只保留 10 页、5,000 条真实记录，原始快照标注 collection_complete=false，不能描述成全岛完整覆盖。
- 历史客流是月份/日类型/小时聚合；清洗用月初日期承载小时索引，不代表月初当天实测。车型容量、估算人数、部分速度/路段时间来自原脚本规则，不能当作真实人数或实测延误。
- 本机后端、隧道需要保持运行；本机网络出口变化时需重新限定 SSH 安全组来源，3306 仍保持不开放。

这些限制已明确保留，不影响已完成的核心业务数据恢复、模型预测和真实接口验证。
