# 建立 BusMind 云数据库隧道（本地 3307 -> 阿里云 ECS 的 127.0.0.1:3306）
#
# 用法：
#   在仓库根目录执行
#     pwsh -File tools/dev/start-cloud-db-tunnel.ps1
#   隧道保持前台运行；另开一个终端启动后端：
#     .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001
#
# 前置条件：
#   - 本机已有 SSH 私钥 id_rsa_busmind_linux.key，且存在 ~/.ssh/config_busmind 中的 busmind-linux-ecs 别名；
#   - 云上安全组已放行本机公网 IP 到 22 端口，3306 不对外开放（只能走这条隧道）。
#
# 仓库根目录 .env 的 DATABASE_URL 指向 127.0.0.1:3307，脚本建立后后端即可读到云上真实数据。

param(
    [int]$Port = 3307,
    [string]$SshConfig = "$env:USERPROFILE\.ssh\config_busmind",
    [string]$SshHost = "busmind-linux-ecs"
)

if (-not (Test-Path $SshConfig)) {
    Write-Error "找不到 SSH 配置：$SshConfig"
    exit 1
}

Write-Host "正在建立隧道 127.0.0.1:$Port -> ${SshHost}:127.0.0.1:3306 ..."

ssh -F $SshConfig `
    -N `
    -o ExitOnForwardFailure=yes `
    -o ServerAliveInterval=30 `
    -L "127.0.0.1:${Port}:127.0.0.1:3306" `
    $SshHost

Write-Host "隧道已关闭。"
