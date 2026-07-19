import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.project import Project
from app.models.user import User
from app.repositories.project_repository import ProjectRepository


class ProjectService:
    def __init__(self, db: Session):
        self.db = db
        self.projects = ProjectRepository(db)

    def list_projects(self, user: User) -> list[Project]:
        return self.projects.list_by_user(user.id)

    def create_project(
        self,
        user: User,
        *,
        name: str,
        description: str | None = None,
    ) -> Project:
        project = self.projects.create(
            user_id=user.id,
            name=name,
            description=description,
        )
        self.db.commit()
        self.db.refresh(project)
        return project

    def get_project(self, user: User, project_id: uuid.UUID) -> Project:
        return self._get_owned_project(user, project_id)

    def update_project(
        self,
        user: User,
        project_id: uuid.UUID,
        *,
        name: str | None = None,
        description: str | None = ...,
    ) -> Project:
        project = self._get_owned_project(user, project_id)
        project = self.projects.update(
            project,
            name=name,
            description=description,
        )
        self.db.commit()
        self.db.refresh(project)
        return project

    def delete_project(self, user: User, project_id: uuid.UUID) -> None:
        project = self._get_owned_project(user, project_id)
        self.projects.delete(project)
        self.db.commit()

    def _get_owned_project(self, user: User, project_id: uuid.UUID) -> Project:
        project = self.projects.get_by_id(project_id)
        if project is None or project.user_id != user.id:
            # Hide existence of other users' projects.
            raise NotFoundError("Project not found")
        return project
