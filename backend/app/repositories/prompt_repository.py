import uuid

from sqlalchemy.orm import Session

from app.models.prompt import Prompt


class PromptRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_project_id(self, project_id: uuid.UUID) -> Prompt | None:
        return self.db.query(Prompt).filter(Prompt.project_id == project_id).first()

    def create(
        self,
        *,
        project_id: uuid.UUID,
        system_prompt: str = "",
        model: str = "gpt-4o-mini",
        temperature: float = 0.7,
    ) -> Prompt:
        prompt = Prompt(
            project_id=project_id,
            system_prompt=system_prompt,
            model=model,
            temperature=temperature,
        )
        self.db.add(prompt)
        self.db.flush()
        self.db.refresh(prompt)
        return prompt

    def update(
        self,
        prompt: Prompt,
        *,
        system_prompt: str | None = None,
        model: str | None = None,
        temperature: float | None = None,
    ) -> Prompt:
        if system_prompt is not None:
            prompt.system_prompt = system_prompt
        if model is not None:
            prompt.model = model.strip()
        if temperature is not None:
            prompt.temperature = temperature
        self.db.add(prompt)
        self.db.flush()
        self.db.refresh(prompt)
        return prompt
