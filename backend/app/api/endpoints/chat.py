import uuid

from fastapi import APIRouter, Depends

from app.api.deps import get_chat_service, get_current_user
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import ChatService

router = APIRouter(prefix="/conversations", tags=["chat"])


@router.post("/{conversation_id}/chat", response_model=ChatResponse)
def chat(
    conversation_id: uuid.UUID,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    chat_service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    return chat_service.chat(
        current_user,
        conversation_id,
        content=payload.content,
        model=payload.model,
        file_ids=payload.file_ids,
    )
