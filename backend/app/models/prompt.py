import uuid

from sqlalchemy import Column, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


class Prompt(Base):
    __tablename__ = "prompts"
    __table_args__ = (UniqueConstraint("project_id", name="uq_prompts_project_id"),)

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    system_prompt = Column(Text, nullable=False, default="")
    model = Column(String(128), nullable=False, default="gpt-4o-mini")
    temperature = Column(Float, nullable=False, default=0.7)

    project = relationship("Project", back_populates="prompt")
