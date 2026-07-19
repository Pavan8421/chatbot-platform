import uuid

from sqlalchemy.orm import Session

from app.models.project import Project


class ProjectRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_by_user(self, user_id: uuid.UUID) -> list[Project]:
        return (
            self.db.query(Project)
            .filter(Project.user_id == user_id)
            .order_by(Project.created_at.desc())
            .all()
        )

    def get_by_id(self, project_id: uuid.UUID) -> Project | None:
        return self.db.get(Project, project_id)

    def create(
        self,
        *,
        user_id: uuid.UUID,
        name: str,
        description: str | None,
    ) -> Project:
        project = Project(
            user_id=user_id,
            name=name.strip(),
            description=description.strip() if description else None,
        )
        self.db.add(project)
        self.db.flush()
        self.db.refresh(project)
        return project

    def update(
        self,
        project: Project,
        *,
        name: str | None = None,
        description: str | None = ...,
    ) -> Project:
        if name is not None:
            project.name = name.strip()
        if description is not ...:
            project.description = description.strip() if description else None
        self.db.add(project)
        self.db.flush()
        self.db.refresh(project)
        return project

    def delete(self, project: Project) -> None:
        self.db.delete(project)
        self.db.flush()
