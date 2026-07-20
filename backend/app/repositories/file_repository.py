import uuid

from sqlalchemy.orm import Session

from app.models.project_file import ProjectFile


class FileRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_by_project(self, project_id: uuid.UUID) -> list[ProjectFile]:
        return (
            self.db.query(ProjectFile)
            .filter(ProjectFile.project_id == project_id)
            .order_by(ProjectFile.created_at.desc())
            .all()
        )

    def get_by_id(self, file_id: uuid.UUID) -> ProjectFile | None:
        return self.db.get(ProjectFile, file_id)

    def create(
        self,
        *,
        project_id: uuid.UUID,
        provider_file_id: str,
        filename: str,
        mime_type: str | None,
        size: int,
    ) -> ProjectFile:
        row = ProjectFile(
            project_id=project_id,
            provider_file_id=provider_file_id,
            filename=filename,
            mime_type=mime_type,
            size=size,
        )
        self.db.add(row)
        self.db.flush()
        self.db.refresh(row)
        return row

    def delete(self, project_file: ProjectFile) -> None:
        self.db.delete(project_file)
        self.db.flush()
