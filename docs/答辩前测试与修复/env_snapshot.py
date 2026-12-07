"""只读环境快照：数据库、数据量、数据新鲜度、权限与运行进程。"""
from __future__ import annotations

import json
import socket
import subprocess
import time
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).parent / "evidence"
EVIDENCE.mkdir(exist_ok=True)

url = make_url(dotenv_values(ROOT / ".env")["DATABASE_URL"])
out: dict = {
    "generated_at_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "database": {"host": url.host, "port": url.port, "database": url.database},
    "tcp": {},
}
for port in (3307, 8001, 5173):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=3):
            out["tcp"][str(port)] = "reachable"
    except OSError as exc:
        out["tcp"][str(port)] = type(exc).__name__

engine = create_engine(url, connect_args={"connect_timeout": 5})
with engine.connect() as conn:
    out["database"].update({
        "version": conn.execute(text("SELECT VERSION()")).scalar(),
        "hostname": conn.execute(text("SELECT @@hostname")).scalar(),
    })
    out["grants"] = [r[0] for r in conn.execute(text("SHOW GRANTS FOR CURRENT_USER"))]
    tables = [r[0] for r in conn.execute(text("SHOW TABLES")).fetchall()]
    counts = {}
    for table in tables:
        counts[table] = conn.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar()
    out["tables"] = counts
    freshness = {}
    for table in ("lta_bus_arrival", "bus_eta_status", "bus_load_status",
                  "passenger_flow_trend", "traffic_speed_bands", "bus_vehicle"):
        columns = [r[0] for r in conn.execute(text(
            "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA=:s AND TABLE_NAME=:t"),
            {"s": url.database, "t": table})]
        target = next((c for c in ("query_time", "last_reported_at", "record_time",
                                   "observed_at", "created_at", "updated_at")
                       if c in columns), None)
        if target:
            value = conn.execute(text(f"SELECT MAX(`{target}`) FROM `{table}`")).scalar()
            freshness[table] = {"column": target, "max": str(value) if value else None}
    out["freshness"] = freshness

for key, command in {
    "backend_process": ["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process | Where-Object {$_.CommandLine -like '*run_recovery_backend*'} | Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress"],
    "git_status": ["git", "status", "--porcelain"],
    "git_head": ["git", "log", "--oneline", "-1"],
}.items():
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=30)
        out[key] = result.stdout.strip()
    except Exception as exc:  # noqa: BLE001
        out[key] = f"ERR:{type(exc).__name__}"

(EVIDENCE / "runtime-snapshot.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=2))
