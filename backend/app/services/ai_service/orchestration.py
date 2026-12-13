from __future__ import annotations

import re
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from threading import RLock
from uuid import uuid4

from app.schemas.ai_travel import AiMode, AiTravelRequest
from app.schemas.recommendation import Preference, RouteRecommendation
from app.services.ai_service.station_resolution import extract_station_name_plan


@dataclass(slots=True)
class ConversationSnapshot:
    conversation_id: str
    routes: list[RouteRecommendation] = field(default_factory=list)
    start_station_id: int | None = None
    end_station_id: int | None = None
    preference: Preference = Preference.BALANCED
    selected_route_id: str | None = None
    alternative_history: list[str] = field(default_factory=list)
    preference_source: str = 'default'
    active_domain: str = 'route'
    domain_slots: dict = field(default_factory=dict)


class ConversationStore:
    """Small process-local LRU store for short-lived assistant conversations."""

    def __init__(self, max_conversations: int = 500) -> None:
        self.max_conversations = max_conversations
        self._items: OrderedDict[str, ConversationSnapshot] = OrderedDict()
        self._lock = RLock()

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

    def create_id(self) -> str:
        return uuid4().hex

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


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
        elif any(word in question for word in ("比较", "对比", "推荐一条", "推荐一个", "推荐哪")):
            # "Compare and recommend one, explaining why" needs the candidate
            # pool. The word 原因 must not turn it into a one-route explanation.
            inferred_mode = AiMode.SUGGEST
        elif any(word in question for word in self._EXPLAIN_WORDS):
            inferred_mode = AiMode.EXPLAIN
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
        names = extract_station_name_plan(question)
        start_station_id = question_start_id or (request.start_station_id if names.start_name else None) or (snapshot.start_station_id if snapshot else None) or request.start_station_id
        end_station_id = question_end_id or (request.end_station_id if names.end_name else None) or (snapshot.end_station_id if snapshot else None) or request.end_station_id
        extracted_preference = _extract_preference(question)
        text_mentions_any = (
            question_start_id is not None or question_end_id is not None
        )
        resolved_both = start_station_id is not None and end_station_id is not None
        if request.mode is None and mode == AiMode.QA and not has_non_route_task and (has_named_station_pair or text_mentions_any):
            mode = AiMode.SUGGEST
            action = 'recommend'
        if (
            request.mode is None
            and mode == AiMode.QA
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
        if mode == AiMode.SUGGEST and action == "answer":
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


conversation_store = ConversationStore()


class ScopedConversationStore:
    """Keep public conversation ids while isolating authenticated snapshots."""
    def __init__(self, base, owner):
        self.base, self.owner = base, owner

    def get(self, conversation_id):
        item = self.base.get(f'{self.owner}:{conversation_id}') if conversation_id else None
        return replace(item, conversation_id=conversation_id) if item else None

    def save(self, snapshot):
        self.base.save(replace(snapshot, conversation_id=f'{self.owner}:{snapshot.conversation_id}'))

    def create_id(self):
        return self.base.create_id()
