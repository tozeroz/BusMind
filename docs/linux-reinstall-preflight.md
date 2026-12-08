# BusMind 切换 Linux 前确认单

**迁移已完成：**本文件保留重装前备份与计划记录。现系统为 Ubuntu 26.04.1 LTS，MySQL 与正式后端恢复结果以 [最终报告](ecs-database-recovery-report.md) 为准。

日期：2026-12-07（Asia/Shanghai）。目标为现有实例 `i-2zeii4g70dl9wqchaem0` / `iZ0dl9wqchaem0Z` / **47.94.184.66**。

当前仅准备迁移，**尚未停止实例或更换操作系统**。用户将自行创建快照；必须等快照状态可用、用户核对其他需要保留的内容并明确确认后，才执行更换。没有创建额外实例、磁盘、付费镜像或自动快照。

**后续状态更新：**用户随后提供控制台截图，显示同一实例和公网 IP 已运行 Ubuntu 26.04 64 位；更换由用户在控制台执行，工具没有发起重装，快照可用状态尚未独立核实。按现有系统继续恢复，不要求再次重装 24.04。Ubuntu 官方 26.04 发布说明包含 MySQL 8.4 LTS（当前安全更新为 8.4.13），可继续使用与 Windows 备份相同主版本。[Ubuntu 26.04 说明](https://documentation.ubuntu.com/release-notes/26.04/summary-for-lts-users/)。

对新系统的 SSH 22 握手可达，严格校验停止在首次 Linux 主机密钥未登记阶段；未忽略校验、未向新系统发送账号密码。首次 ssh-keyscan 未取得候选公钥，未登记为可信。下一步从控制台/Workbench 核对新主机指纹并确认登录用户名，再用已生成的 RSA 密钥实际验证登录，安装并恢复 MySQL。

## 已导入的数据

Windows Server 2022 上的 MySQL 8.4.13（8.4.13.1 更新包）已运行，仅监听 `127.0.0.1:3306`。数据库 `busmind`，数据目录 `C:\BusMind\mysql-data`，配置 `C:\BusMind\my.ini`。应用账号只具有该库 SELECT/INSERT/UPDATE/DELETE 权限。

原有建表 SQL 已执行：15 张基础表、2 个视图。全部导入事务已完成，基础表共 **677,190 行**；不同表存在派生/状态记录，合计不代表独立公交事件数。

| 表 | 行数 |
| --- | ---: |
| bus_station | 5,210 |
| bus_line | 805 |
| line_station | 26,972 |
| bus_vehicle | 771 |
| bus_eta_status | 839 |
| bus_load_status | 839 |
| passenger_flow_trend | 609,745 |
| map_road_segment | 26,170 |
| lta_bus_arrival | 839 |
| traffic_speed_bands | 5,000 |

其余 5 张表 user_account、user_query_history、location_poi、passenger_flow_prediction、email_verification_code 均为 0 行，没有伪造历史用户、查询记录或预测结果。客流包含 202608、202609、202610；道路速度仍是明确标注的局部采集。原始快照的采集时间保存在 raw 元数据中，不能将现有快照误称为实时刷新已恢复。

## 已完成实例外数据库备份

执行程序为服务器安装包中的 **mysqldump.exe**，使用 single-transaction、routines、events、triggers、no-tablespaces、set-gtid-purged=OFF。输出为标准 SQL，再 gzip 压缩；没有复制正在运行的 MySQL 数据目录来冒充逻辑备份。

- ECS 原始 SQL：`C:\BusMindRecovery\backup\busmind-before-linux-20261207-214052.sql`
- ECS 压缩备份：`C:\BusMindRecovery\backup\busmind-before-linux-20261207-214052.sql.gz`
- **本机副本：`E:\大学\26小学期\code\database\backup\busmind-before-linux-20261207-214052.sql.gz`**
- 本机清单：`database/backup/manifest-before-linux.json`
- 本机复核记录：`database/backup/local-verification-before-linux.json`
- SQL：101,390,013 字节；压缩后：10,949,979 字节。
- gzip SHA256：`7F617082B8EEB6972EEFCDBAC8E8CFEDEABE358C6C78AE574B948C953C5FEB36`
- SQL SHA256：`E12655772D77614D519F845B7EAB8C29EE208469DBA209C933881A808D32F7DA`

备份在服务器创建的隔离验证库中实际恢复，15 张表行数全部一致；客流 total_flow 合计 718,963,048、站点 ID 合计 254,820,845 均一致。本机已重算压缩 SHA256、完整解压检查 gzip CRC 并复算未压缩 SHA256，结果一致。因此数据库备份已在实例之外，不依赖待更换的系统盘。

验证库名见 manifest 的 RestoreSchema。恢复校验主要证明表数据可恢复；不能代替最终 Linux 上的业务接口和视图依赖验收。Windows 上的隔离验证库与本次部署文件都是当前迁移过程新建的，没有触及旧服务器资源。

## 需要保留的内容

| 内容 | 当前保留位置/处理 |
| --- | --- |
| 数据库 schema 与业务数据 | 上述本机 SQL gzip、manifest 和本机复核记录；等待用户创建的额外快照 |
| 数据来源与清洗结果 | 本机 data/raw/lta/recovery-20261207、recovery-20261207-august-probe 及 data/processed/recovery-20261207；源文件与输出校验和已记录 |
| 代码、未提交修改、模型 | 本机项目原位保留；linear/XGBoost 既有产物已加载预测，不重训 |
| 共享配置 `.env` | 仅保留本机，不打印、不提交、不写入报告；正式 DATABASE_URL 尚未修改 |
| 新 Linux SSH 私钥与应用凭据 | 本机 database/recovery-local，Git 忽略且 ACL 限制当前用户访问；不上传私钥到 ECS/OSS 或聊天 |
| 服务器管理员 Desktop/Documents/Downloads | 已分别压缩并下载至本机 database/recovery-local/system-disk-preservation，ZIP 完整性已检查；未输出个人文件内容 |
| 系统盘其他项目 | 私有清单 database/recovery-local/system-disk-preservation/other-system-disk-items.json，仍需用户核对；扫描计数不等于确认文件可删除 |

系统盘只观察到 C 盘；常见用户目录合计 4 个文件（3,324 字节），另有 3 个非标准顶层目录。没有自动认定这些目录可以删除。实例快照应由用户确认状态可用；快照留档与跨系统 SQL 恢复是不同用途。

## 推荐的新系统与费用边界

推荐 **Ubuntu 24.04 LTS，x86_64/amd64，公共镜像**，保留现有 2 核 4 GB、40 GB 系统盘与公网/安全组设置，不扩容。Ubuntu 官方提供该版本标准安全维护至 2029 年 5 月；MySQL 从官方 APT 仓库选择 8.4 LTS，与当前备份保持同主版本。[Ubuntu 生命周期](https://ubuntu.com/about/release-cycle)、[MySQL 官方 APT 仓库](https://dev.mysql.com/downloads/repo/apt/)。

阿里云说明：更换操作系统功能本身免费，但付费镜像、系统盘扩容会产生费用；更换系统盘会永久清除原系统盘数据。提交前必须核对实际页面的费用和磁盘容量，不选择付费镜像或新增收费选项。[官方更换系统盘说明](https://help.aliyun.com/zh/ecs/user-guide/replace-the-operating-system-of-an-instance)。用户另行创建快照，本任务不代为下单或假定快照已经可用。

## Linux SSH 密钥登录方案

Linux 使用独立 **RSA 4096** 密钥，适配阿里云官方列出的导入算法。私钥已在本机生成并校验配对、限制 ACL；不会在服务器生成私钥。

- 拟用云端密钥对名称：`busmind-linux-20261207`，地域华北2（北京）。
- 要导入阿里云的**公钥文件**：`C:\Users\18170\.ssh\id_rsa_busmind_linux.key.pub`（已从项目迁出）。
- 私钥：同目录 `id_rsa_busmind_linux.key`，只保留本机，不复制到控制台、ECS 或聊天。
- 在控制台选择“创建/导入密钥对 → 导入已有公钥”，复制上述 `.pub` 内容；更换操作系统时选择该密钥对。算法与流程见 [阿里云密钥对说明](https://help.aliyun.com/zh/ecs/user-guide/instance-logon-credential-management)。
- 登录名优先使用控制台支持的 `ecs-user`，通过 sudo 管理；如镜像/页面使用 root，按实际登录名更新本机配置。
- Linux 配置：`C:\Users\18170\.ssh\config_busmind`，独立主机指纹文件。重装会生成新主机指纹，需经控制台/Workbench 核对后登记，不直接忽略主机密钥校验。
- 保留 SSH 22 的 `120.244.110.47/32` 规则，3306 不开放。连接成功后再建立 `127.0.0.1:13307 → 127.0.0.1:3306` 测试隧道；正式连接验证通过后才调整共享配置。

## Linux 上的恢复顺序

1. 用户确认快照可用、其他系统盘项目已核对，并明确同意更换；在现有实例上选择 Ubuntu 公共镜像与上述密钥对，核对费用后执行。
2. SSH 登录核实 `/etc/os-release`、实例身份和磁盘，安装 MySQL 8.4 LTS，保持回环监听，重建权限受限的应用账号。
3. 校验并上传本机 SQL gzip，解压后导入空的 busmind 库，按 manifest 核对表行数/总量。不要直接复制 Windows MySQL 数据目录。
4. 通过 SSH 隧道启动本机隔离后端，真实请求验证站点、线路、候选路线、推荐评分与助手业务工具调用；验证新鲜数据刷新。
5. 成功后更新正式共享连接配置，生成 Linux 上最终备份与恢复说明。当前仍未完成这些 Linux/接口验收，goal 不算完成。
