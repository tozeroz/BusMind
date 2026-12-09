from __future__ import annotations

from fastapi import APIRouter, Depends
from copy import copy
from sqlalchemy.orm import Session
from app.dependencies.auth import get_db, get_optional_user
from app.models.user import User
from app.services.personalization_service import PersonalizedRecommendationService
from app.services.ai_service.orchestration import ScopedConversationStore, _extract_preference

from app.api.v1.dependencies import get_ai_service
from app.core.api_response import ApiResponse, success_response
from app.schemas.ai_travel import AiTravelRequest
from app.services.ai_service import AiTravelService

router = APIRouter(tags=["AI Travel Assistant"])


@router.post("/ai/travel", response_model=ApiResponse)
async def ai_travel(
    request: AiTravelRequest,
    service: AiTravelService = Depends(get_ai_service),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ApiResponse:
    service = copy(service)
    explicit = 'preference' in request.model_fields_set or _extract_preference(request.question or '') is not None
    service.store = ScopedConversationStore(service.store, f'user:{user.user_id}' if user else 'anonymous')
    snapshot = service.store.get(request.conversation_id)
    if snapshot and snapshot.preference_source == 'explicit':
        explicit = True
    service.recommendation_service = PersonalizedRecommendationService(service.recommendation_service, db, user.user_id if user else None, explicit)
    result = await service.answer(request)
    return success_response(result, "req_ai")
