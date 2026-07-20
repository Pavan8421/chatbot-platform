import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import get_conversation_service, get_current_user
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
)
from app.services.conversation_service import ConversationService

project_conversations_router = APIRouter(prefix="/projects", tags=["conversations"])
conversations_router = APIRouter(prefix="/conversations", tags=["conversations"])


@project_conversations_router.get(
    "/{project_id}/conversations",
    response_model=list[ConversationResponse],
)
def list_conversations(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    conversation_service: ConversationService = Depends(get_conversation_service),
) -> list[ConversationResponse]:
    conversations = conversation_service.list_conversations(current_user, project_id)
    return [ConversationResponse.model_validate(c) for c in conversations]


@project_conversations_router.post(
    "/{project_id}/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    project_id: uuid.UUID,
    payload: ConversationCreate,
    current_user: User = Depends(get_current_user),
    conversation_service: ConversationService = Depends(get_conversation_service),
) -> ConversationResponse:
    conversation = conversation_service.create_conversation(
        current_user,
        project_id,
        title=payload.title,
    )
    return ConversationResponse.model_validate(conversation)


@conversations_router.get("/{conversation_id}", response_model=ConversationResponse)
def get_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    conversation_service: ConversationService = Depends(get_conversation_service),
) -> ConversationResponse:
    conversation = conversation_service.get_conversation(current_user, conversation_id)
    return ConversationResponse.model_validate(conversation)


@conversations_router.patch("/{conversation_id}", response_model=ConversationResponse)
def update_conversation(
    conversation_id: uuid.UUID,
    payload: ConversationUpdate,
    current_user: User = Depends(get_current_user),
    conversation_service: ConversationService = Depends(get_conversation_service),
) -> ConversationResponse:
    conversation = conversation_service.update_conversation(
        current_user,
        conversation_id,
        title=payload.title,
    )
    return ConversationResponse.model_validate(conversation)


@conversations_router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    conversation_service: ConversationService = Depends(get_conversation_service),
) -> None:
    conversation_service.delete_conversation(current_user, conversation_id)
