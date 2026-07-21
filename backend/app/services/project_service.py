import logging
import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.project import Project
from app.models.user import User
from app.repositories.project_repository import ProjectRepository


logger = logging.getLogger(__name__)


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
        self._commit(action="project_create", user_id=user.id, project_id=project.id)
        self.db.refresh(project)
        logger.info(
            "Project creation completed",
            extra={
                "action": "project_create",
                "user_id": str(user.id),
                "project_id": str(project.id),
            },
        )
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
        self._commit(action="project_update", user_id=user.id, project_id=project.id)
        self.db.refresh(project)
        logger.info(
            "Project update completed",
            extra={
                "action": "project_update",
                "user_id": str(user.id),
                "project_id": str(project.id),
            },
        )
        return project

    def delete_project(self, user: User, project_id: uuid.UUID) -> None:
        project = self._get_owned_project(user, project_id)
        self.projects.delete(project)
        self._commit(action="project_delete", user_id=user.id, project_id=project_id)
        logger.info(
            "Project deletion completed",
            extra={
                "action": "project_delete",
                "user_id": str(user.id),
                "project_id": str(project_id),
            },
        )

    def _get_owned_project(self, user: User, project_id: uuid.UUID) -> Project:
        project = self.projects.get_by_id(project_id)
        if project is None or project.user_id != user.id:
            # Hide existence of other users' projects.
            raise NotFoundError("Project not found")
        return project

    def _commit(
        self,
        *,
        action: str,
        user_id: uuid.UUID,
        project_id: uuid.UUID,
    ) -> None:
        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            logger.exception(
                "Database transaction failed during project operation",
                extra={
                    "action": action,
                    "user_id": str(user_id),
                    "project_id": str(project_id),
                },
            )
            raise
