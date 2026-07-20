import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProjectFileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    provider_file_id: str
    filename: str
    mime_type: str | None = None
    size: int
    created_at: datetime


class ProjectFileListResponse(BaseModel):
    items: list[ProjectFileResponse] = Field(default_factory=list)
