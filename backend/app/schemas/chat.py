import uuid

from pydantic import BaseModel, Field

from app.schemas.message import MessageResponse


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=16_000)
    model: str | None = Field(default=None, min_length=1, max_length=128)
    file_ids: list[uuid.UUID] = Field(default_factory=list)


class ChatResponse(BaseModel):
    user_message: MessageResponse
    assistant_message: MessageResponse
