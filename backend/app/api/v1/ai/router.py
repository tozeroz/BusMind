from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_ai_service
from app.core.api_response import ApiResponse, success_response
from app.dependencies.auth import get_db
from app.schemas.ai_travel import AiFeedbackRequest, AiTravelRequest
from app.services.ai_feedback import record_feedback
from app.services.ai_service import AiTravelService

router = APIRouter(tags=["AI Travel Assistant"])


@router.post("/ai/travel", response_model=ApiResponse)
async def ai_travel(
    request: AiTravelRequest,
    service: AiTravelService = Depends(get_ai_service),
) -> ApiResponse:
    result = await service.answer(request)
    return success_response(result, "req_ai")


@router.post("/ai/feedback", response_model=ApiResponse, status_code=201)
async def ai_feedback(
    request: AiFeedbackRequest,
    db: Session = Depends(get_db),
) -> ApiResponse:
    # Anonymous feedback is accepted: the defence demo has no login step.
    recorded = record_feedback(
        db,
        helpful=request.helpful,
        conversation_id=request.conversation_id,
        question=request.question,
        reason=request.reason,
        mode=request.mode,
    )
    return success_response(recorded, "req_ai_feedback")
