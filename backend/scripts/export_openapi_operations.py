"""Export the backend OpenAPI operation list for the frontend contract test.

Usage (from the repository root):

    uv run --no-sync python backend/scripts/export_openapi_operations.py

The output is a stable test fixture so ``frontend/tests/api-contract.mjs`` can
compare the frontend contract against the backend even when no server is
running.  The test still prefers a live backend when one is reachable.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))
sys.path.insert(0, str(PROJECT_ROOT))

from app.main import app  # noqa: E402

OUTPUT = PROJECT_ROOT / "frontend" / "tests" / "openapi-operations.json"
_HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}


def main() -> int:
    schema = app.openapi()
    operations = sorted(
        f"{method.upper()} {path}"
        for path, item in schema.get("paths", {}).items()
        for method in item
        if method.lower() in _HTTP_METHODS
    )
    OUTPUT.write_text(
        json.dumps({"operations": operations}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {len(operations)} operations to {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
