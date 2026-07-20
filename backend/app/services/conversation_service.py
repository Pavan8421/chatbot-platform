import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFoundError
from app.models.conversation import Conversation
from app.models.user import User
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.project_repository import ProjectRepository
from app.services.project_service import ProjectService


class ConversationService:
    def __init__(self, db: Session):
        self.db = db
        self.conversations = ConversationRepository(db)
        self.projects = ProjectService(db)
        self.project_repo = ProjectRepository(db)

    def list_conversations(self, user: User, project_id: uuid.UUID) -> list[Conversation]:
        self.projects.get_project(user, project_id)
        return self.conversations.list_by_project(project_id)

    def create_conversation(
        self,
        user: User,
        project_id: uuid.UUID,
        *,
        title: str | None = None,
    ) -> Conversation:
        self.projects.get_project(user, project_id)
        resolved_title = self._resolve_create_title(project_id, title)
        conversation = self.conversations.create(
            project_id=project_id,
            title=resolved_title,
        )
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def get_conversation(self, user: User, conversation_id: uuid.UUID) -> Conversation:
        return self._get_owned_conversation(user, conversation_id)

    def update_conversation(
        self,
        user: User,
        conversation_id: uuid.UUID,
        *,
        title: str,
    ) -> Conversation:
        cleaned = title.strip()
        if not cleaned:
            raise AppError("Title is required", code="validation_error")

        conversation = self._get_owned_conversation(user, conversation_id)
        conversation = self.conversations.update(conversation, title=cleaned)
        self.db.commit()
        self.db.refresh(conversation)
        return conversation

    def delete_conversation(self, user: User, conversation_id: uuid.UUID) -> None:
        conversation = self._get_owned_conversation(user, conversation_id)
        self.conversations.delete(conversation)
        self.db.commit()

    def _resolve_create_title(self, project_id: uuid.UUID, title: str | None) -> str:
        if title is not None:
            cleaned = title.strip()
            if cleaned:
                return cleaned
        next_number = self.conversations.count_by_project(project_id) + 1
        return f"Conversation {next_number}"

    def _get_owned_conversation(
        self,
        user: User,
        conversation_id: uuid.UUID,
    ) -> Conversation:
        conversation = self.conversations.get_by_id(conversation_id)
        if conversation is None:
            raise NotFoundError("Conversation not found")

        project = self.project_repo.get_by_id(conversation.project_id)
        if project is None or project.user_id != user.id:
            raise NotFoundError("Conversation not found")

        return conversation
