import uuid

from fastapi import APIRouter, Depends, File, UploadFile, status

from app.api.deps import get_current_user, get_file_service
from app.core.exceptions import AppError
from app.models.user import User
from app.schemas.file import ConversationFileListResponse, ConversationFileResponse
from app.services.file_service import FileService

router = APIRouter(prefix="/conversations", tags=["conversation-files"])


@router.get("/{conversation_id}/files", response_model=ConversationFileListResponse)
def list_conversation_files(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    file_service: FileService = Depends(get_file_service),
) -> ConversationFileListResponse:
    rows = file_service.list_conversation_files(current_user, conversation_id)
    return ConversationFileListResponse(
        items=[ConversationFileResponse.model_validate(row) for row in rows],
    )


@router.post(
    "/{conversation_id}/files",
    response_model=ConversationFileResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_conversation_file(
    conversation_id: uuid.UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    file_service: FileService = Depends(get_file_service),
) -> ConversationFileResponse:
    filename = (file.filename or "").strip()
    if not filename:
        raise AppError("Filename is required", code="validation_error")

    content = await file.read()
    row = file_service.upload_conversation_file(
        current_user,
        conversation_id,
        filename=filename,
        content=content,
        mime_type=file.content_type,
    )
    return ConversationFileResponse.model_validate(row)


@router.delete(
    "/{conversation_id}/files/{file_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_conversation_file(
    conversation_id: uuid.UUID,
    file_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    file_service: FileService = Depends(get_file_service),
) -> None:
    file_service.delete_conversation_file(current_user, conversation_id, file_id)
