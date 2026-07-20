import uuid

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user, get_message_service
from app.models.user import User
from app.schemas.message import MessagePageResponse
from app.services.message_service import MessageService

router = APIRouter(prefix="/conversations", tags=["messages"])


@router.get("/{conversation_id}/messages", response_model=MessagePageResponse)
def list_messages(
    conversation_id: uuid.UUID,
    cursor: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    message_service: MessageService = Depends(get_message_service),
) -> MessagePageResponse:
    return message_service.list_messages(
        current_user,
        conversation_id,
        cursor=cursor,
        limit=limit,
    )
