import uuid

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, get_prompt_service
from app.models.user import User
from app.schemas.prompt import PromptResponse, PromptUpdate
from app.services.prompt_service import PromptService

router = APIRouter(prefix="/projects", tags=["prompts"])


@router.get("/{project_id}/prompt", response_model=PromptResponse)
def get_prompt(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    prompt_service: PromptService = Depends(get_prompt_service),
) -> PromptResponse:
    prompt = prompt_service.get_prompt(current_user, project_id)
    return PromptResponse.model_validate(prompt)


@router.put("/{project_id}/prompt", response_model=PromptResponse)
def upsert_prompt(
    project_id: uuid.UUID,
    payload: PromptUpdate,
    current_user: User = Depends(get_current_user),
    prompt_service: PromptService = Depends(get_prompt_service),
) -> PromptResponse:
    data = payload.model_dump(exclude_unset=True)
    prompt = prompt_service.upsert_prompt(
        current_user,
        project_id,
        system_prompt=data.get("system_prompt"),
        model=data.get("model"),
        temperature=data.get("temperature"),
    )
    return PromptResponse.model_validate(prompt)
