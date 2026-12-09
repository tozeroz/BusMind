"""Account-scoped, evidence-based personalization; never mutates shared route cache."""
from __future__ import annotations

import json
import logging
import math
from collections import Counter
from datetime import timedelta
from uuid import uuid4

from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time_utils import utc_now_naive
from app.models.user import QueryHistory
from app.schemas.personalization import PreferenceSettings
from app.schemas.recommendation import Preference

SETTINGS_TYPE = '__preferences__'
SELECTION_TYPE = 'route_selection'
LABELS = {'balanced': '均衡', 'comfort': '舒适', 'fastest': '最快', 'less_walking': '少步行', 'less_transfer': '少换乘'}
logger = logging.getLogger(__name__)


def _json(value):
    try:
        data = json.loads(value or '{}')
        return data if isinstance(data, dict) else {}
    except (ValueError, TypeError):
        return {}


def get_settings(db: Session, user_id: int):
    row = db.query(QueryHistory).filter_by(user_id=user_id, query_type=SETTINGS_TYPE).order_by(QueryHistory.history_id.desc()).first()
    return PreferenceSettings.model_validate(_json(row.query_content) if row else {})


def save_settings(db: Session, user_id: int, value: PreferenceSettings):
    # Reuse the existing reserved-record convention (favorites use the same table).
    rows = db.query(QueryHistory).filter_by(user_id=user_id, query_type=SETTINGS_TYPE).all()
    for row in rows:
        db.delete(row)
    db.add(QueryHistory(user_id=user_id, query_type=SETTINGS_TYPE, query_content=value.model_dump_json()))
    db.commit()
    return profile(db, user_id)


def selection_rows(db, user_id):
    return db.query(QueryHistory).filter(QueryHistory.user_id == user_id, QueryHistory.query_type == SELECTION_TYPE,
        QueryHistory.created_at >= utc_now_naive() - timedelta(days=30)).order_by(QueryHistory.created_at.desc()).limit(500).all()


def profile(db, user_id):
    configured = get_settings(db, user_id)
    rows = selection_rows(db, user_id)
    votes = Counter()
    counts = Counter()
    for row in rows:
        data = _json(row.query_content)
        age = max(0, (utc_now_naive() - row.created_at).total_seconds() / 86400)
        for pref in data.get('evidence_preferences', []):
            if pref in LABELS:
                votes[pref] += math.exp(-age / 30)
                counts[pref] += 1
    eligible_votes = {pref: weight for pref, weight in votes.items() if counts[pref] >= 3}
    inferred = max(eligible_votes, key=eligible_votes.get) if eligible_votes else None
    source = 'disabled' if not configured.enabled else 'saved' if configured.preference else 'history' if inferred else 'default'
    effective = configured.preference or inferred or 'balanced' if configured.enabled else 'balanced'
    return {'settings': configured.model_dump(), 'sample_count': len(rows), 'window_days': 30,
        'inferred_preference': inferred, 'effective_preference': effective, 'source': source,
        'basis': [f'最近30天有 {counts[p]} 次选择在当次候选中{LABELS[p]}指标最优' for p in sorted(counts)],
        'evidence_counts': dict(counts), 'history_bonus_limit': 8,
        'notice': '仅分析实际选择；至少3次同类证据才推断偏好。清除选择历史不会删除收藏。'}


def _snapshot(route):
    return {'schema_version': 1, 'route_id': route.route_id, 'line_ids': route.line_ids,
        'start': route.boarding_station.station_id, 'end': route.alighting_station.station_id,
        'origin_name': route.boarding_station.station_name, 'destination_name': route.alighting_station.station_name,
        'line_names': [s.line_name for s in route.segments],
        'segments': [[s.line_id, s.boarding_station_id, s.alighting_station_id] for s in route.segments],
        'fastest': route.total_time_minutes, 'comfort': route.predicted_load.load_score,
        'less_walking': route.walk_time_minutes, 'less_transfer': route.transfer_count}


def issue_selection_tokens(items, user_id):
    if user_id is None:
        return items
    snapshots = [_snapshot(item) for item in items]
    output = []
    for item, chosen in zip(items, snapshots):
        evidence = []
        for pref in ('fastest', 'comfort', 'less_walking', 'less_transfer'):
            values = [s[pref] for s in snapshots]
            best = max(values) if pref == 'comfort' else min(values)
            if len(set(values)) > 1 and chosen[pref] == best:
                evidence.append(pref)
        token = jwt.encode({'sub': str(user_id), 'purpose': SELECTION_TYPE, 'jti': uuid4().hex,
            'exp': utc_now_naive() + timedelta(hours=24), 'selection': {**chosen, 'evidence_preferences': evidence}},
            settings.SECRET_KEY, algorithm=settings.ALGORITHM)
        output.append(item.model_copy(update={'selection_token': token}))
    return output


def record_selection(db, user_id, token):
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if payload.get('sub') != str(user_id) or payload.get('purpose') != SELECTION_TYPE:
            raise ValueError('路线选择凭据不属于当前账号')
        chosen = payload['selection']
        event_id = payload['jti']
    except (JWTError, KeyError, TypeError) as exc:
        raise ValueError('路线选择凭据无效或已过期，请重新查询') from exc
    # Repeated clicks on the same offered route are idempotent.
    existing = db.query(QueryHistory).filter_by(user_id=user_id, query_type=SELECTION_TYPE, result_summary=event_id).first()
    if existing:
        return {'history_id': existing.history_id, 'recorded': False}
    row = QueryHistory(user_id=user_id, query_type=SELECTION_TYPE,
        origin_name=chosen['origin_name'], destination_name=chosen['destination_name'],
        query_content=json.dumps(chosen, ensure_ascii=False), result_summary=event_id)
    # selected_route_id is BIGINT: keep graph ids in the versioned JSON snapshot.
    db.add(row)
    db.commit()
    return {'history_id': row.history_id, 'recorded': True}


def clear_selections(db, user_id):
    db.query(QueryHistory).filter_by(user_id=user_id, query_type=SELECTION_TYPE).delete(synchronize_session=False)
    db.commit()
    return profile(db, user_id)


class PersonalizedRecommendationService:
    def __init__(self, base, db, user_id, explicit=None):
        self.base, self.db, self.user_id, self.explicit = base, db, user_id, explicit
        self.gateway = getattr(base, 'gateway', None)

    async def recommend(self, request):
        explicit = 'preference' in request.model_fields_set if self.explicit is None else self.explicit
        info, rows = None, []
        if self.user_id is not None:
            try:
                info = profile(self.db, self.user_id)
                if info['settings']['enabled']:
                    rows = selection_rows(self.db, self.user_id)
            except Exception:
                logger.exception('Personalization unavailable; retaining base recommendation')
                self.db.rollback()
        effective = request.preference if explicit or info is None else Preference(info['effective_preference'])
        if effective == Preference.LOW_LOAD:
            effective = Preference.COMFORT
        source = 'explicit' if explicit else info['source'] if info else 'default'
        # An inferred preference is history too: keep the balanced factual base
        # score, and express its entire influence inside the same 8-point cap.
        scoring_preference = Preference.BALANCED if source == 'history' else effective
        result = await self.base.recommend(request.model_copy(update={'preference': scoring_preference}))
        items = [r.model_copy(deep=True) for r in result.items]
        enabled = bool(info and info['settings']['enabled'])
        best_score = max((r.experience_score for r in items), default=0)
        bonuses = {}
        for item in items:
            snap = _snapshot(item)
            matches = []
            for row in rows:
                old = _json(row.query_content)
                if old.get('start') == snap['start'] and old.get('end') == snap['end'] and old.get('segments') == snap['segments']:
                    matches.append(row)
            strength = sum(math.exp(-max(0, (utc_now_naive() - r.created_at).total_seconds()/86400)/30) for r in matches)
            preference_bonus = 0.0
            if source == 'history':
                field = effective.value
                values = [_snapshot(r)[field] for r in items]
                span = max(values) - min(values)
                if span:
                    preference_bonus = 4 * ((snap[field] - min(values)) / span if field == 'comfort' else (max(values) - snap[field]) / span)
            bonus = min(8.0, strength * 2 + preference_bonus)
            if item.experience_score < best_score - 8 or item.predicted_eta_minutes > 20:
                bonus = 0.0
            bonuses[item.route_id] = bonus
            reasons = []
            if enabled and (source == 'saved' or (source == 'history' and bonus)):
                reasons.append(('按你保存的' if source == 'saved' else '参考实际选择推断的') + LABELS[effective.value] + '偏好排序')
            if bonus:
                reasons.append(f'最近30天实际选择过相同乘坐区间 {len(matches)} 次，历史合计排序加分 {bonus:.1f}（含推断偏好，上限8）')
            item.personalization = {'applied': bool(reasons), 'source': source, 'preference': effective.value,
                'history_bonus': round(bonus, 4), 'reasons': reasons}
        # Current/saved specific preferences retain their base ordering; history
        # can only break physical-metric ties. Inferred preferences use the cap.
        if enabled and (effective == Preference.BALANCED or source == 'history') and any(bonuses.values()):
            items.sort(key=lambda r: -(r.experience_score + bonuses[r.route_id]))
        elif enabled and effective != Preference.BALANCED:
            metric = {'fastest': lambda r: r.total_time_minutes, 'comfort': lambda r: -r.predicted_load.load_score,
                'less_walking': lambda r: r.walk_time_minutes, 'less_transfer': lambda r: r.transfer_count}[effective.value]
            # Do not cross distinct base priorities, including model ordering.
            i = 0
            while i < len(items):
                j = i + 1
                while j < len(items) and metric(items[j]) == metric(items[i]):
                    j += 1
                items[i:j] = sorted(items[i:j], key=lambda r: -bonuses[r.route_id])
                i = j
        items = issue_selection_tokens(items, self.user_id)
        metadata = {'applied': bool(items and items[0].personalization['applied']), 'source': source,
            'preference': effective.value, 'sample_count': info['sample_count'] if info else 0,
            'reasons': items[0].personalization['reasons'] if items else []}
        return result.model_copy(update={'items': items, 'preference': effective,
            'recommended_route_id': items[0].route_id if items else None, 'personalization': metadata})
