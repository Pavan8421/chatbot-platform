import uuid

from pydantic import BaseModel, ConfigDict, Field


class PromptUpdate(BaseModel):
    system_prompt: str | None = None
    model: str | None = Field(default=None, min_length=1, max_length=128)
    temperature: float | None = Field(default=None, ge=0, le=2)


class PromptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    system_prompt: str
    model: str
    temperature: float
