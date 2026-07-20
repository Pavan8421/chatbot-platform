import uuid

from sqlalchemy.orm import Session

from app.models.conversation import Conversation


class ConversationRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_by_project(self, project_id: uuid.UUID) -> list[Conversation]:
        return (
            self.db.query(Conversation)
            .filter(Conversation.project_id == project_id)
            .order_by(Conversation.updated_at.desc())
            .all()
        )

    def count_by_project(self, project_id: uuid.UUID) -> int:
        return (
            self.db.query(Conversation)
            .filter(Conversation.project_id == project_id)
            .count()
        )

    def get_by_id(self, conversation_id: uuid.UUID) -> Conversation | None:
        return self.db.get(Conversation, conversation_id)

    def create(self, *, project_id: uuid.UUID, title: str) -> Conversation:
        conversation = Conversation(
            project_id=project_id,
            title=title.strip() or "Conversation 1",
        )
        self.db.add(conversation)
        self.db.flush()
        self.db.refresh(conversation)
        return conversation

    def update(self, conversation: Conversation, *, title: str) -> Conversation:
        conversation.title = title.strip()
        self.db.add(conversation)
        self.db.flush()
        self.db.refresh(conversation)
        return conversation

    def delete(self, conversation: Conversation) -> None:
        self.db.delete(conversation)
        self.db.flush()
