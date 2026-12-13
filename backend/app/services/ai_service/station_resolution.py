"""Resolve free-text station names in the AI assistant.

The orchestrator intentionally only understands numeric station ids.  Users type
names ("Blk 36", "New Tech Pk"), so this module bridges the gap:

1. extract an origin/destination phrase from a route-like question;
2. normalize common suffixes such as "站点"/"站";
3. let the data gateway search by partial name/stop code;
4. resolve unique matches, or return an explicit clarification when a name is
   unknown or ambiguous.

It is deliberately rule-based: no extra model call, no guessing when several
stations match.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from app.services.intelligence_gateway import StationData


_ROUTE_HINT = re.compile(
    r"(?:从|由|怎么走|怎么去|如何走|怎么坐|路线|帮我找|推荐|换乘|直达|去往|到(?!站(?:时间|时刻))|去|目的地|终点|起点)"
)

# The end lookahead stops before question words so "从 A 到 B 怎么走" captures
# exactly "B" instead of "B 怎么走".
_END_LOOKAHEAD = r"(?=$|[，,。！？?；;]|的(?:候选|推荐)?路线|怎么|如何|哪条|最快|不太挤|想|要|吧)"

_PAIR_PATTERNS = (
    re.compile(
        r"(?:从|由)\s*(?P<start>.+?)\s*(?:去往|到(?!站(?:时间|时刻))|往|至|去|抵达)\s*(?P<end>.+?)"
        + _END_LOOKAHEAD
    ),
    re.compile(
        r"(?P<start>.+?)\s*(?:去往|到(?!站(?:时间|时刻))|往|至)\s*(?P<end>.+?)" + _END_LOOKAHEAD
    ),
)
_END_ONLY = re.compile(
    r"(?:去往|去|往|到(?!站(?:时间|时刻))|抵达)\s*(?P<end>.+?)" + _END_LOOKAHEAD
)
_START_ONLY = re.compile(
    r"(?:从|由)\s*(?P<start>.+?)(?=$|[，,。！？?；;]|出发|启程|怎么|如何|哪条|最快|不太挤|想|要|吧)"
)

_NAME_PREFIX = re.compile(
    r"^(?:从|由|起点|出发站|起始站|终点|目的地|到达站|站点|站)[：:\s]*"
)
_NAME_SUFFIX = re.compile(r"(?:的)?(?:公交)?(?:站点|站台|车站|巴士站|站)$")


@dataclass(frozen=True, slots=True)
class StationNamePlan:
    start_name: str | None = None
    end_name: str | None = None


@dataclass(frozen=True, slots=True)
class StationMatch:
    kind: str  # "resolved" | "ambiguous" | "not_found"
    station: StationData | None = None
    candidates: tuple[StationData, ...] = ()


@dataclass(frozen=True, slots=True)
class StationNameClarification:
    missing_field: str
    answer: str


def extract_station_name_plan(question: str | None) -> StationNamePlan:
    """Extract origin/destination names from a route-like question."""

    text = (question or "").strip()
    if not text or not _ROUTE_HINT.search(text):
        return StationNamePlan()

    changed = re.search(r'^(?:目的地|终点)?\s*(?:改到|改成|换到|换成)\s*(.+?)' + _END_LOOKAHEAD, text)
    if changed:
        return StationNamePlan(end_name=normalize_station_name(changed.group(1)))

    for pattern in _PAIR_PATTERNS:
        match = pattern.search(text)
        if match:
            return StationNamePlan(
                start_name=normalize_station_name(match.group("start")),
                end_name=normalize_station_name(match.group("end")),
            )

    match = _END_ONLY.search(text)
    if match:
        return StationNamePlan(end_name=normalize_station_name(match.group("end")))

    match = _START_ONLY.search(text)
    if match:
        return StationNamePlan(start_name=normalize_station_name(match.group("start")))

    return StationNamePlan()


def normalize_station_name(value: str | None) -> str | None:
    """Normalize a user phrase into a station-search keyword."""

    text = (value or "").strip()
    text = text.strip("，,。！？?；;：:、 \t\r\n")
    text = _NAME_PREFIX.sub("", text).strip()
    text = _NAME_SUFFIX.sub("", text).strip()
    text = re.sub(r"\s+", " ", text)
    return text or None


def resolve_station_name(
    keyword: str,
    candidates: Iterable[StationData],
) -> StationMatch:
    """Pick a station only when the match is unambiguous."""

    ordered = _rank_candidates(keyword, list(candidates))
    if not ordered:
        return StationMatch(kind="not_found")

    key = keyword.casefold().strip()
    exact = [
        station
        for station in ordered
        if station.station_name.casefold().strip() == key
        or str(station.station_id) == keyword.strip()
    ]
    if len(exact) == 1:
        return StationMatch(kind="resolved", station=exact[0])
    if len(ordered) == 1:
        return StationMatch(kind="resolved", station=ordered[0])

    return StationMatch(kind="ambiguous", candidates=tuple(ordered[:5]))


def build_ambiguous_answer(keyword: str, candidates: Iterable[StationData]) -> str:
    lines = "\n".join(
        f"- {station.station_name}（{station.station_id}）" for station in candidates
    )
    return (
        f"找到多个匹配「{keyword}」的站点，请补充更完整的站名后重试：\n{lines}"
    )


def build_not_found_answer(keyword: str) -> str:
    return f"没有找到站点「{keyword}」。请检查站名，或直接输入站码（如 59009）。"


def _rank_candidates(keyword: str, candidates: list[StationData]) -> list[StationData]:
    key = keyword.casefold().strip()
    if not key:
        return candidates

    def score(station: StationData) -> tuple[int, str]:
        name = station.station_name.casefold().strip()
        if name == key or str(station.station_id) == keyword.strip():
            rank = 0
        elif name.startswith(key) and (
            len(name) == len(key) or not name[len(key)].isalnum()
        ):
            rank = 1
        elif key in name:
            rank = 2
        else:
            rank = 3
        return (rank, name)

    return sorted(candidates, key=score)
