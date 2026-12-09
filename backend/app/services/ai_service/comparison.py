"""Deterministic multi-route comparison for the AI assistant.

"比较 Bus 852 和 Bus 854" must not be left to the model: the numbers come from
the recommendation service and the table layout is fixed so the answer stays
stable across runs.  The model is not called for compare requests; the service
returns the rendered table directly.
"""

from __future__ import annotations

import re

from app.schemas.recommendation import RouteRecommendation

_LINE_NUMBER = re.compile(r"(?:bus|巴士|线路|线)\s*0*(\d{1,4})", re.IGNORECASE)
_BARE_NUMBER = re.compile(r"(?<![\d.晚点第])(\d{2,4})(?![\d.]|\s*分钟|\s*站|\s*路)")

_LOAD_LABELS = {
    "seats_available": "有座",
    "standing_available": "可站立",
    "limited_standing": "较拥挤",
}


def extract_line_numbers(question: str | None) -> list[str]:
    """Extract service numbers the user wants to compare, in order."""

    text = question or ""
    numbers = [match.group(1) for match in _LINE_NUMBER.finditer(text)]
    if len(numbers) < 2:
        numbers = [match.group(1) for match in _BARE_NUMBER.finditer(text)]

    ordered: list[str] = []
    for number in numbers:
        normalized = number.lstrip("0") or "0"
        if normalized not in ordered:
            ordered.append(normalized)
    return ordered


def route_service_numbers(route: RouteRecommendation) -> set[str]:
    numbers: set[str] = set()
    for segment in route.segments:
        for match in re.finditer(r"(\d{2,4})", segment.line_name or ""):
            numbers.add(match.group(1).lstrip("0") or "0")
    return numbers


def select_routes_for_comparison(
    routes: list[RouteRecommendation],
    numbers: list[str],
) -> tuple[list[RouteRecommendation], bool]:
    """Return at least two routes to compare and whether they matched the question."""

    wanted = set(numbers)
    matched = [route for route in routes if route_service_numbers(route) & wanted]
    if len(matched) >= 2:
        return matched[:4], True
    if len(matched) == 1:
        rest = [route for route in routes if route not in matched]
        return (matched + rest[:1])[:4], True
    return routes[:2], False


def build_comparison_answer(
    routes: list[RouteRecommendation],
    *,
    matched: bool,
) -> str:
    if len(routes) < 2:
        return "至少需要两条候选路线才能对比。请先告诉我要比较的线路，或提供起点和终点。"

    header = "| 线路 | 预计等待 | 客载 | 步行 | 换乘 | 总时长 | 体验分 |"
    divider = "| --- | --- | --- | --- | --- | --- | --- |"
    rows = [header, divider]
    for route in routes:
        line_names = " → ".join(segment.line_name for segment in route.segments) or route.route_id
        load = _LOAD_LABELS.get(
            route.predicted_load.predicted_load_level.value, "未知"
        )
        rows.append(
            f"| {line_names} | {route.predicted_eta_minutes:.1f} 分钟 | {load} "
            f"| {route.walk_time_minutes:.1f} 分钟 | {route.transfer_count} 次 "
            f"| {route.total_time_minutes:.1f} 分钟 | {route.experience_score:.1f} |"
        )

    best_experience = max(routes, key=lambda route: route.experience_score)
    fastest = min(routes, key=lambda route: route.total_time_minutes)
    least_walk = min(routes, key=lambda route: route.walk_time_minutes)

    def name(route: RouteRecommendation) -> str:
        return " → ".join(segment.line_name for segment in route.segments) or route.route_id

    lines = [
        ("以下对比基于当前推荐结果（客载为预测值）：" if matched else "没识别出具体线路，先对比前两条候选："),
        "",
        *rows,
        "",
    ]
    if best_experience.route_id == fastest.route_id:
        lines.append(f"综合最优：{name(best_experience)}（体验分最高且总时长最短）。")
    else:
        lines.append(f"体验最好：{name(best_experience)}（{best_experience.experience_score:.1f} 分）。")
        lines.append(f"时间最短：{name(fastest)}（{fastest.total_time_minutes:.1f} 分钟）。")
    if least_walk.route_id not in (best_experience.route_id, fastest.route_id):
        lines.append(f"步行最少：{name(least_walk)}（{least_walk.walk_time_minutes:.1f} 分钟）。")
    lines.append("如果需要，我可以按“最舒适/最快/少步行”重新排序。")
    return "\n".join(lines)
