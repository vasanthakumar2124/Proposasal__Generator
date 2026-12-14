from dataclasses import dataclass, field
from typing import Literal


TaskComplexity = Literal["simple", "medium", "complex"]


@dataclass
class ModelConfig:
    provider: str
    model: str
    cost_per_input_token: float = 0.0
    cost_per_output_token: float = 0.0


MODEL_REGISTRY: dict[str, dict[str, ModelConfig]] = {
    "gemini": {
        "default": ModelConfig("gemini", "gemini-3.6-flash", 0.00000015, 0.00000060),
    },
    "cerebras": {
        "default": ModelConfig("cerebras", "gpt-oss-120b", 0.00000060, 0.00000060),
    },
    "groq": {
        "fast": ModelConfig("groq", "openai/gpt-oss-20b", 0.00000010, 0.00000010),
        "default": ModelConfig("groq", "openai/gpt-oss-120b", 0.00000059, 0.00000079),
    },
    "nvidia": {
        # nemotron-3.5-lightning-30b-a3b: 30B total / 3B active MoE, fastest
        # model on the free tier — used as the fast fallback when Groq's 100k
        # TPD window is exhausted.
        # llama-3.3-nemotron-super-49b-v1.5: 49B derived from Llama 3.3 70B,
        # strong reasoning/chat, used as the default tier.
        # Both confirmed live on integrate.api.nvidia.com/v1 (Sep 2026).
        "fast": ModelConfig("nvidia", "nvidia/nemotron-3.5-lightning-30b-a3b", 0.0, 0.0),
        "default": ModelConfig("nvidia", "nvidia/llama-3.3-nemotron-super-49b-v1.5", 0.0, 0.0),
    },
}

TASK_MODEL_MAP: dict[TaskComplexity, list[tuple[str, str]]] = {
    "simple": [("groq", "fast"), ("nvidia", "fast"), ("groq", "default")],
    "medium": [("groq", "default"), ("groq", "fast"), ("nvidia", "default")],
    "complex": [("groq", "default"), ("groq", "fast"), ("nvidia", "default")],
}

# Provider chain for RFP extraction — Gemini is primary because it handles
# the full ~16K-token RFP prompt without truncation. Other agents (writer,
# reviewer, requirements) use TASK_MODEL_MAP above and stay on Groq/NVIDIA.
RFP_PROVIDER_CHAIN: list[tuple[str, str]] = [
    ("gemini", "default"),
    ("groq", "default"),
    ("groq", "fast"),
    ("nvidia", "default"),
]
