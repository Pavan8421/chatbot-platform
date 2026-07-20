from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMMessage:
    role: str
    content: str


@dataclass(frozen=True)
class LLMResult:
    content: str
    token_usage: int | None = None


class LLMProvider(ABC):
    """Provider-agnostic chat completion interface."""

    @abstractmethod
    def generate(
        self,
        *,
        messages: list[LLMMessage],
        model: str,
        temperature: float,
        system_prompt: str = "",
        file_ids: list[str] | None = None,
    ) -> LLMResult:
        raise NotImplementedError
