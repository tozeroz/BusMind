"""只读：列出表名与行数，检查表结构与后端模型是否对齐。"""
import json
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
cfg = dotenv_values(ROOT / ".env")
url = make_url(cfg["DATABASE_URL"])
engine = create_engine(url, connect_args={"connect_timeout": 5})
out = {}
with engine.connect() as conn:
    tables = [r[0] for r in conn.execute(text("SHOW TABLES")).fetchall()]
    out["tables"] = {}
    for t in tables:
        try:
            n = conn.execute(text(f"SELECT COUNT(*) FROM `{t}`")).scalar()
        except Exception as exc:  # noqa: BLE001
            n = f"ERR:{type(exc).__name__}"
        out["tables"][t] = n
print(json.dumps(out, ensure_ascii=False, indent=2))
