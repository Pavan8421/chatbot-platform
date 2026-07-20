import uuid

from fastapi import APIRouter, Depends, File, UploadFile, status

from app.api.deps import get_current_user, get_file_service
from app.core.exceptions import AppError
from app.models.user import User
from app.schemas.file import ProjectFileListResponse, ProjectFileResponse
from app.services.file_service import FileService

router = APIRouter(prefix="/projects", tags=["project-files"])


@router.get("/{project_id}/files", response_model=ProjectFileListResponse)
def list_project_files(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    file_service: FileService = Depends(get_file_service),
) -> ProjectFileListResponse:
    rows = file_service.list_project_files(current_user, project_id)
    return ProjectFileListResponse(
        items=[ProjectFileResponse.model_validate(row) for row in rows],
    )


@router.post(
    "/{project_id}/files",
    response_model=ProjectFileResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_project_file(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    file_service: FileService = Depends(get_file_service),
) -> ProjectFileResponse:
    filename = (file.filename or "").strip()
    if not filename:
        raise AppError("Filename is required", code="validation_error")

    content = await file.read()
    row = file_service.upload_project_file(
        current_user,
        project_id,
        filename=filename,
        content=content,
        mime_type=file.content_type,
    )
    return ProjectFileResponse.model_validate(row)


@router.delete(
    "/{project_id}/files/{file_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_project_file(
    project_id: uuid.UUID,
    file_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    file_service: FileService = Depends(get_file_service),
) -> None:
    file_service.delete_project_file(current_user, project_id, file_id)
