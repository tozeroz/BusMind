from __future__ import annotations

import json
import logging
import os
import re
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

from app.core.intelligence_settings import settings
from app.schemas.ai_travel import AiMode, AiTravelRequest
from app.schemas.recommendation import Preference, RouteRecommendation
from app.services.ai_service.faq import find_faq_entry

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ConversationSnapshot:
    conversation_id: str
    routes: list[RouteRecommendation] = field(default_factory=list)
    start_station_id: int | None = None
    end_station_id: int | None = None
    preference: Preference = Preference.BALANCED
    selected_route_id: str | None = None
    alternative_history: list[str] = field(default_factory=list)


class ConversationStore:
    """Small process-local LRU store for short-lived assistant conversations.

    When ``persist_path`` is configured the snapshots are also written to a JSON
    file (atomic replace), so a backend restart keeps the last conversations
    instead of silently losing them.
    """

    def __init__(
        self,
        max_conversations: int = 500,
        persist_path: str | Path | None = None,
    ) -> None:
        self.max_conversations = max_conversations
        self.persist_path = Path(persist_path) if persist_path else None
        self._items: OrderedDict[str, ConversationSnapshot] = OrderedDict()
        self._lock = RLock()
        self._load()

    def get(self, conversation_id: str | None) -> ConversationSnapshot | None:
        if not conversation_id:
            return None
        with self._lock:
            snapshot = self._items.get(conversation_id)
            if snapshot is not None:
                self._items.move_to_end(conversation_id)
            return snapshot

    def save(self, snapshot: ConversationSnapshot) -> None:
        with self._lock:
            self._items[snapshot.conversation_id] = snapshot
            self._items.move_to_end(snapshot.conversation_id)
            while len(self._items) > self.max_conversations:
                self._items.popitem(last=False)
            self._persist_locked()

    def create_id(self) -> str:
        return uuid4().hex

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._persist_locked()

    def _load(self) -> None:
        if self.persist_path is None or not self.persist_path.exists():
            return
        try:
            payload = json.loads(self.persist_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("AI conversation store snapshot is unreadable: %s", self.persist_path)
            return
        if not isinstance(payload, list):
            return
        for item in payload:
            snapshot = _snapshot_from_dict(item)
            if snapshot is not None:
                self._items[snapshot.conversation_id] = snapshot
        while len(self._items) > self.max_conversations:
            self._items.popitem(last=False)

    def _persist_locked(self) -> None:
        if self.persist_path is None:
            return
        payload = [_snapshot_to_dict(snapshot) for snapshot in self._items.values()]
        try:
            self.persist_path.parent.mkdir(parents=True, exist_ok=True)
            temp_path = self.persist_path.with_suffix(self.persist_path.suffix + ".tmp")
            temp_path.write_text(
                json.dumps(payload, ensure_ascii=False),
                encoding="utf-8",
            )
            os.replace(temp_path, self.persist_path)
        except OSError as exc:  # pragma: no cover - depends on the filesystem
            logger.warning("failed to persist AI conversations: %s", exc)


def _snapshot_to_dict(snapshot: ConversationSnapshot) -> dict[str, Any]:
    return {
        "conversation_id": snapshot.conversation_id,
        "routes": [route.model_dump(mode="json") for route in snapshot.routes],
        "start_station_id": snapshot.start_station_id,
        "end_station_id": snapshot.end_station_id,
        "preference": snapshot.preference.value,
        "selected_route_id": snapshot.selected_route_id,
        "alternative_history": list(snapshot.alternative_history),
    }


def _snapshot_from_dict(payload: Any) -> ConversationSnapshot | None:
    if not isinstance(payload, dict) or not payload.get("conversation_id"):
        return None
    try:
        routes = [
            RouteRecommendation.model_validate(item)
            for item in payload.get("routes", [])
        ]
        preference = Preference(payload.get("preference") or Preference.BALANCED.value)
    except (ValueError, TypeError):
        return None
    return ConversationSnapshot(
        conversation_id=str(payload["conversation_id"]),
        routes=routes,
        start_station_id=payload.get("start_station_id"),
        end_station_id=payload.get("end_station_id"),
        preference=preference,
        selected_route_id=payload.get("selected_route_id"),
        alternative_history=list(payload.get("alternative_history") or []),
    )


@dataclass(frozen=True, slots=True)
class IntentResolution:
    mode: AiMode
    action: str
    start_station_id: int | None
    end_station_id: int | None
    preference: Preference
    route_id: str | None
    route_index: int | None = None


class RuleBasedTravelOrchestrator:
    _ALTERNATIVE_WORDS = ("换一条", "换一个", "另一条", "其他路线", "别的路线")
    _EXPLAIN_WORDS = ("为什么", "解释", "原因", "为何")
    _COMPARE_WORDS = ("比较", "对比", "区别", "差别", "哪个更", "谁更", "哪个好", "胜过")
    _WEATHER_WORDS = ("天气", "下雨", "带伞", "紫外线", "气温", "温度", "闷热", "雨大")
    # Route intent beats FAQ: "从 A 到 B 怎么走，顺带说下票价" should still route.
    _ROUTE_INTENT_WORDS = (
        "怎么走",
        "怎么去",
        "怎么坐",
        "路线推荐",
        "帮我找",
        "规划一条",
        "换乘方案",
    )
    _SUGGEST_WORDS = (
        "推荐",
        "怎么走",
        "怎么去",
        "怎么坐",
        "如何去",
        "路线推荐",
        "出行方案",
        "方案",
        "规划",
        "找",
        "查",
    )
    _NON_ROUTE_WORDS = (
        "天气",
        "规则",
        "公告",
        "账号",
        "登录",
        "注册",
        "票价",
        "优惠",
        "投诉",
        "失物",
    )

    def resolve(
        self,
        request: AiTravelRequest,
        snapshot: ConversationSnapshot | None,
        *,
        has_named_station_pair: bool = False,
    ) -> IntentResolution:
        question = request.question or ""
        action = "answer"
        if any(word in question for word in self._ALTERNATIVE_WORDS):
            inferred_mode = AiMode.SUGGEST
            action = "alternative"
        elif any(word in question for word in self._EXPLAIN_WORDS):
            inferred_mode = AiMode.EXPLAIN
        elif self._looks_like_compare(question):
            # "比较 Bus 852 和 Bus 854" must produce a fixed table, not a
            # free-form model comparison.
            inferred_mode = AiMode.SUGGEST
            action = "compare"
        elif self._looks_like_weather(question):
            inferred_mode = AiMode.QA
            action = "weather"
        elif self._looks_like_faq(question):
            inferred_mode = AiMode.QA
            action = "faq"
        elif any(word in question for word in self._SUGGEST_WORDS):
            inferred_mode = AiMode.SUGGEST
        else:
            inferred_mode = AiMode.QA

        has_non_route_task = any(word in question for word in self._NON_ROUTE_WORDS)
        if (
            request.mode is None
            and inferred_mode == AiMode.SUGGEST
            and has_non_route_task
        ):
            # "查一下天气" contains 查 but is not a route request.
            inferred_mode = AiMode.QA
        mode = request.mode or inferred_mode
        if request.mode == AiMode.SUGGEST and action == "answer":
            action = "recommend"

        question_start_id = _extract_station_id(question, is_start=True)
        question_end_id = _extract_station_id(question, is_start=False)
        explicit_start_id = request.start_station_id or question_start_id
        explicit_end_id = request.end_station_id or question_end_id
        start_station_id = explicit_start_id or (
            snapshot.start_station_id if snapshot else None
        )
        end_station_id = explicit_end_id or (
            snapshot.end_station_id if snapshot else None
        )
        extracted_preference = _extract_preference(question)
        text_mentions_any = (
            question_start_id is not None or question_end_id is not None
        )
        resolved_both = start_station_id is not None and end_station_id is not None
        if (
            request.mode is None
            and mode == AiMode.QA
            and action == "answer"
            and resolved_both
            and not has_non_route_task
            and (
                text_mentions_any
                or extracted_preference is not None
                or has_named_station_pair
            )
        ):
            # Natural route requests such as "从 A 到 B" or "哪条最快" already
            # identify both stations (in text, page context or snapshot).
            # Plain QA such as "下一班车多久到" must stay QA even though the
            # page always sends its current journey ids.
            mode = AiMode.SUGGEST
            action = "recommend"
        if mode == AiMode.SUGGEST and action == "answer" and (
            text_mentions_any
            or extracted_preference is not None
            or "preference" in request.model_fields_set
        ):
            action = "recommend"
        preference = extracted_preference or request.preference
        if (
            extracted_preference is None
            and preference == Preference.BALANCED
            and snapshot is not None
            and "preference" not in request.model_fields_set
        ):
            preference = snapshot.preference

        return IntentResolution(
            mode=mode,
            action=action,
            start_station_id=start_station_id,
            end_station_id=end_station_id,
            preference=preference,
            route_id=request.route_id or _extract_route_id(question),
            route_index=_extract_route_index(question),
        )

    def _looks_like_faq(self, question: str) -> bool:
        """Stable policy questions (fare, lost & found, ...) bypass routing."""

        if find_faq_entry(question) is None:
            return False
        return not any(word in question for word in self._ROUTE_INTENT_WORDS)

    def _looks_like_weather(self, question: str) -> bool:
        """Weather questions are answered from NEA context, not route search."""

        if not any(word in question for word in self._WEATHER_WORDS):
            return False
        return not any(word in question for word in self._ROUTE_INTENT_WORDS)

    def _looks_like_compare(self, question: str) -> bool:
        """Only explicit multi-candidate comparisons, not "比较舒适"."""

        if any(word in question for word in ("对比", "区别", "差别", "vs", "VS")):
            return True
        if any(word in question for word in ("哪个更", "谁更", "哪个好", "哪条更", "哪个快")):
            return True
        if "比较" in question:
            # "比较 Bus 852 和 Bus 854" / "比较一下这两条" — "比较舒适" is an adverb.
            return bool(re.search(r"(?:和|与|跟|同)\s*\S", question)) or "这两条" in question
        return False


def _extract_station_id(question: str, *, is_start: bool) -> int | None:
    patterns = (
        (
            r"(?:起点|起始站|出发站)(?:是|为|站|编号|ID|id|[:：#])?\s*(\d+)"
            r"(?!\s*(?:号|路|点|分钟|个|次|元|楼|层|门|口|站台|人))",
            r"从\s*(?:站点|站|#)?\s*(\d+)"
            r"(?!\s*(?:号|路|点|分钟|个|次|元|楼|层|门|口|站台|人))",
        )
        if is_start
        else (
            r"(?:终点|目的地|到达站)(?:是|为|站|编号|ID|id|[:：#])?\s*(\d+)"
            r"(?!\s*(?:号|路|点|分钟|个|次|元|楼|层|门|口|站台|人))",
            r"(?:去|往|到|抵达)\s*(?:站点|站|#)?\s*(\d+)"
            r"(?!\s*(?:号|路|点|分钟|个|次|元|楼|层|门|口|站台|人))",
        )
    )
    for pattern in patterns:
        match = re.search(pattern, question)
        if match and int(match.group(1)) > 0:
            return int(match.group(1))
    return None


def _extract_preference(question: str) -> Preference | None:
    mappings = (
        (
            ("不太挤", "不挤", "不拥挤", "宽松", "人少", "舒适", "有座", "客流低"),
            Preference.COMFORT,
        ),
        (("少走", "少步行"), Preference.LESS_WALKING),
        (("少换乘", "不换乘", "直达"), Preference.LESS_TRANSFER),
        (("最快", "时间最短", "赶时间"), Preference.FASTEST),
    )
    for words, preference in mappings:
        if any(word in question for word in words):
            return preference
    if _has_explicit_balanced_preference(question):
        return Preference.BALANCED
    return None


def _has_explicit_balanced_preference(question: str) -> bool:
    # "综合" alone can be part of a place name (e.g. 综合市场), so require an
    # explicit preference phrase or a sentence boundary.
    return bool(
        re.search(
            r"(?:均衡|综合)(?:一点|一些|优先|就行|方案|的)?"
            r"(?=$|[，。！？,\s]|走|来|吧|呢)",
            question,
        )
    )


def _extract_route_id(question: str) -> str | None:
    match = re.search(r"\broute[-_][A-Za-z0-9_-]+\b", question, re.IGNORECASE)
    return match.group(0) if match else None


def _extract_route_index(question: str) -> int | None:
    match = re.search(r"第\s*(\d+)\s*条", question)
    return int(match.group(1)) - 1 if match and int(match.group(1)) > 0 else None


conversation_store = ConversationStore(
    persist_path=settings.ai_conversation_store_path
)
