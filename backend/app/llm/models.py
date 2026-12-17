from dataclasses import dataclass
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
        "fast": ModelConfig("nvidia", "qwen/qwen4-35b-a3b", 0.0, 0.0),
        "default": ModelConfig("nvidia", "nvidia/nemotron-3.5-super-vl-120b-a12b", 0.0, 0.0),
    },
}

TASK_MODEL_MAP: dict[TaskComplexity, list[tuple[str, str]]] = {
    "simple": [("groq", "fast"), ("nvidia", "fast"), ("groq", "default"), ("gemini", "default")],
    "medium": [("groq", "default"), ("groq", "fast"), ("nvidia", "default"), ("gemini", "default")],
    "complex": [("groq", "default"), ("groq", "fast"), ("nvidia", "default"), ("gemini", "default")],
}

# Provider chain for RFP extraction — Gemini (with thinking_budget=0) handles
# large RFP contexts quickly; Groq & NVIDIA serve as fallbacks.
RFP_PROVIDER_CHAIN: list[tuple[str, str]] = [
    ("gemini", "default"),
    ("groq", "default"),
    ("nvidia", "default"),
    ("groq", "fast"),
]

# Free-tier Gemini 3.6 Flash delivers richer, non-repetitive prose and handles full
# grounded context without aggressive 8K TPM throttling; Groq/NVIDIA remain fallbacks.
WRITER_PROVIDER_CHAIN: list[tuple[str, str]] = [
    ("gemini", "default"),
    ("groq", "default"),
    ("nvidia", "default"),
    ("groq", "fast"),
]
