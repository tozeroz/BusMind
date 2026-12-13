from __future__ import annotations

from app.services.ai_service.station_resolution import (
    StationNamePlan,
    build_ambiguous_answer,
    extract_station_name_plan,
    normalize_station_name,
    resolve_station_name,
)
from app.services.intelligence_gateway import StationData


def _station(station_id: int, name: str) -> StationData:
    return StationData(station_id, name, 103.8, 1.3)


def test_extracts_english_station_names_with_suffix() -> None:
    plan = extract_station_name_plan("从Blk 36去往New Tech Pk站点")

    assert plan == StationNamePlan(start_name="Blk 36", end_name="New Tech Pk")


def test_route_comparison_suffix_is_not_part_of_destination() -> None:
    plan = extract_station_name_plan("请比较当前从 Delfi Orchard 到 Dhoby Ghaut Stn 的候选路线，优先舒适")
    assert plan == StationNamePlan(start_name="Delfi Orchard", end_name="Dhoby Ghaut Stn")


def test_extracts_names_without_origin_marker() -> None:
    plan = extract_station_name_plan("Blk 36 到 New Tech Pk 怎么走")

    assert plan == StationNamePlan(start_name="Blk 36", end_name="New Tech Pk")


def test_extracts_destination_only() -> None:
    assert extract_station_name_plan("去New Tech Pk怎么走") == StationNamePlan(
        end_name="New Tech Pk"
    )


def test_extracts_origin_only() -> None:
    assert extract_station_name_plan("从Yishun Int出发") == StationNamePlan(
        start_name="Yishun Int"
    )


def test_plain_qa_questions_do_not_produce_station_names() -> None:
    assert extract_station_name_plan("哪条路线不太挤") == StationNamePlan()
    assert extract_station_name_plan("下一班车多久到") == StationNamePlan()
    assert extract_station_name_plan("最早一班到站时间") == StationNamePlan()


def test_normalizes_chinese_station_suffix() -> None:
    assert normalize_station_name("东门站") == "东门"
    assert normalize_station_name("从 New Tech Pk 站点") == "New Tech Pk"


def test_unique_exact_match_is_resolved() -> None:
    match = resolve_station_name("New Tech Pk", [_station(66021, "New Tech Pk")])

    assert match.kind == "resolved"
    assert match.station is not None
    assert match.station.station_id == 66021


def test_single_partial_match_is_resolved() -> None:
    match = resolve_station_name("Yishun", [_station(59009, "Yishun Int")])

    assert match.kind == "resolved"
    assert match.station is not None
    assert match.station.station_id == 59009


def test_ambiguous_name_returns_candidates() -> None:
    match = resolve_station_name(
        "Blk 36",
        [
            _station(10599, "Opp Blk 36"),
            _station(14489, "Blk 36 Mkt/FC"),
            _station(17159, "Blk 365"),
        ],
    )

    assert match.kind == "ambiguous"
    assert match.station is None
    assert {station.station_id for station in match.candidates} >= {10599, 14489}


def test_unknown_name_is_not_guessed() -> None:
    match = resolve_station_name("不存在的站", [])

    assert match.kind == "not_found"
    assert match.station is None


def test_ambiguous_answer_lists_candidates() -> None:
    answer = build_ambiguous_answer(
        "Blk 36",
        [_station(10599, "Opp Blk 36"), _station(14489, "Blk 36 Mkt/FC")],
    )

    assert "Opp Blk 36（10599）" in answer
    assert "Blk 36 Mkt/FC（14489）" in answer
