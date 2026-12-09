"""Evaluate read-time personalisation offline.

Input is a JSONL file; every line is one historical episode:

    {
      "user_id": 7,
      "origin": "Yishun Int",
      "destination": "Opp Khatib Stn Exit A",
      "selected_route_id": "graph_(854,)_59009_59049_5",
      "candidates": [ { ...RecommendationService 返回的完整路线对象... } ],
      "history": [
        {"selected_route_id": 854, "origin_name": "Yishun Int",
         "destination_name": "Opp Khatib Stn Exit A", "created_at": "2026-12-01T08:00:00+08:00"}
      ]
    }

`history` must only contain records *before* the episode, so the evaluation has
no time leakage.

Usage:
    python backend/scripts/evaluate_personalization.py --input episodes.jsonl [--out report.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"
for candidate in (PROJECT_ROOT, BACKEND_ROOT):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from app.schemas.recommendation import RouteRecommendation  # noqa: E402
from app.services.ai_service.personalization_eval import (  # noqa: E402
    Episode,
    evaluate_episodes,
)


def load_episodes(path: Path) -> list[Episode]:
    episodes: list[Episode] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = line.strip()
        if not text:
            continue
        payload = json.loads(text)
        episodes.append(
            Episode(
                user_id=int(payload["user_id"]),
                origin=str(payload.get("origin") or ""),
                destination=str(payload.get("destination") or ""),
                candidates=[
                    RouteRecommendation.model_validate(item)
                    for item in payload.get("candidates", [])
                ],
                selected_route_id=str(payload["selected_route_id"]),
                history=list(payload.get("history", [])),
            )
        )
    return episodes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="JSONL episode file")
    parser.add_argument("--out", help="optional report path")
    args = parser.parse_args()

    episodes = load_episodes(Path(args.input))
    if not episodes:
        print("no episodes found", file=sys.stderr)
        return 1

    report = evaluate_episodes(episodes)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
