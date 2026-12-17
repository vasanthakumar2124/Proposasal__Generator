import inspect
import logging
from abc import ABC, abstractmethod
from typing import Any

from app.llm import LLMClient, LLMResponse

logger = logging.getLogger("proposalcraft.agents")


class BaseAgent(ABC):
    name: str = "base"

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    @abstractmethod
    def run(self, state: dict) -> dict:
        ...

    def _llm_call(self, prompt: str, **kwargs) -> LLMResponse:
        return self.llm.generate(prompt, **kwargs)

    def _llm_json(self, prompt: str, **kwargs) -> dict:
        if "preferred_providers" in kwargs:
            params = inspect.signature(self.llm.generate_json).parameters
            if "preferred_providers" not in params and not any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
            ):
                kwargs = {k: v for k, v in kwargs.items() if k != "preferred_providers"}
        return self.llm.generate_json(prompt, **kwargs)
