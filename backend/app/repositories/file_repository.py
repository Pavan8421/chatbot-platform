import uuid

from sqlalchemy.orm import Session

from app.models.conversation_file import ConversationFile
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

    def list_by_conversation(
        self,
        conversation_id: uuid.UUID,
    ) -> list[ConversationFile]:
        return (
            self.db.query(ConversationFile)
            .filter(ConversationFile.conversation_id == conversation_id)
            .order_by(ConversationFile.created_at.desc())
            .all()
        )

    def get_conversation_file_by_id(
        self,
        file_id: uuid.UUID,
    ) -> ConversationFile | None:
        return self.db.get(ConversationFile, file_id)

    def create_conversation_file(
        self,
        *,
        conversation_id: uuid.UUID,
        provider_file_id: str,
        filename: str,
        mime_type: str | None,
        size: int,
    ) -> ConversationFile:
        row = ConversationFile(
            conversation_id=conversation_id,
            provider_file_id=provider_file_id,
            filename=filename,
            mime_type=mime_type,
            size=size,
        )
        self.db.add(row)
        self.db.flush()
        self.db.refresh(row)
        return row

    def delete_conversation_file(self, conversation_file: ConversationFile) -> None:
        self.db.delete(conversation_file)
        self.db.flush()

    def list_by_message_ids(
        self,
        message_ids: list[uuid.UUID],
    ) -> list[ConversationFile]:
        if not message_ids:
            return []
        return (
            self.db.query(ConversationFile)
            .filter(ConversationFile.message_id.in_(message_ids))
            .order_by(ConversationFile.created_at.asc())
            .all()
        )

    def link_to_message(
        self,
        *,
        conversation_id: uuid.UUID,
        file_ids: list[uuid.UUID],
        message_id: uuid.UUID,
    ) -> list[ConversationFile]:
        if not file_ids:
            return []
        rows = (
            self.db.query(ConversationFile)
            .filter(
                ConversationFile.id.in_(file_ids),
                ConversationFile.conversation_id == conversation_id,
            )
            .all()
        )
        for row in rows:
            row.message_id = message_id
        self.db.flush()
        for row in rows:
            self.db.refresh(row)
        return rows
