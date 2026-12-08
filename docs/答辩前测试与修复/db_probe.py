"""只读数据库连通性与数据量探测（不写库、不打印凭据）。

用法： .venv\\Scripts\\python.exe docs\\答辩前测试与修复\\db_probe.py
"""
import json
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
cfg = dotenv_values(ROOT / ".env")
url = make_url(cfg["DATABASE_URL"])
print(json.dumps({"host": url.host, "port": url.port, "database": url.database,
                  "driver": url.drivername}, ensure_ascii=False))

engine = create_engine(url, connect_args={"connect_timeout": 5})
result = {"host": url.host, "port": url.port, "database": url.database}
try:
    with engine.connect() as conn:
        result["select_1"] = conn.execute(text("SELECT 1")).scalar() == 1
        result["version"] = conn.execute(text("SELECT VERSION()")).scalar()
        result["hostname"] = conn.execute(text("SELECT @@hostname")).scalar()
        tables = [r[0] for r in conn.execute(text("SHOW TABLES")).fetchall()]
        result["table_count"] = len(tables)
        counts = {}
        for t in ("stations", "bus_lines", "line_stations", "vehicles",
                  "bus_arrivals", "passenger_flow_hourly", "query_history",
                  "user_favorites", "users"):
            if t in tables:
                try:
                    counts[t] = conn.execute(text(f"SELECT COUNT(*) FROM `{t}`")).scalar()
                except Exception as exc:  # noqa: BLE001
                    counts[t] = f"ERR:{type(exc).__name__}"
        result["counts"] = counts
except Exception as exc:  # noqa: BLE001
    result["connect_error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
print(json.dumps(result, ensure_ascii=False, indent=2))
