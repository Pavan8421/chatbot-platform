import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.file import MessageFileResponse


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: str
    content: str
    token_usage: int | None = None
    created_at: datetime
    files: list[MessageFileResponse] = Field(default_factory=list)


class MessagePageResponse(BaseModel):
    items: list[MessageResponse]
    next_cursor: str | None = None
    has_more: bool = False


class MessageListParams(BaseModel):
    cursor: str | None = None
    limit: int = Field(default=50, ge=1, le=100)
