import logging
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFoundError
from app.models.conversation import Conversation
from app.models.user import User
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.project_repository import ProjectRepository
from app.services.project_service import ProjectService


logger = logging.getLogger(__name__)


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
        self._commit(
            action="conversation_create",
            user_id=user.id,
            project_id=project_id,
            conversation_id=conversation.id,
        )
        self.db.refresh(conversation)
        logger.info(
            "Conversation creation completed",
            extra={
                "action": "conversation_create",
                "user_id": str(user.id),
                "project_id": str(project_id),
                "conversation_id": str(conversation.id),
            },
        )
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
        self._commit(
            action="conversation_update",
            user_id=user.id,
            project_id=conversation.project_id,
            conversation_id=conversation.id,
        )
        self.db.refresh(conversation)
        logger.info(
            "Conversation update completed",
            extra={
                "action": "conversation_update",
                "user_id": str(user.id),
                "project_id": str(conversation.project_id),
                "conversation_id": str(conversation.id),
            },
        )
        return conversation

    def delete_conversation(self, user: User, conversation_id: uuid.UUID) -> None:
        conversation = self._get_owned_conversation(user, conversation_id)
        self.conversations.delete(conversation)
        self._commit(
            action="conversation_delete",
            user_id=user.id,
            project_id=conversation.project_id,
            conversation_id=conversation.id,
        )
        logger.info(
            "Conversation deletion completed",
            extra={
                "action": "conversation_delete",
                "user_id": str(user.id),
                "project_id": str(conversation.project_id),
                "conversation_id": str(conversation.id),
            },
        )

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

    def _commit(
        self,
        *,
        action: str,
        user_id: uuid.UUID,
        project_id: uuid.UUID,
        conversation_id: uuid.UUID,
    ) -> None:
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.exception(
                "Database transaction failed during conversation operation",
                extra={
                    "action": action,
                    "user_id": str(user_id),
                    "project_id": str(project_id),
                    "conversation_id": str(conversation_id),
                },
            )
            raise
