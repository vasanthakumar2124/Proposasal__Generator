"""Phase 11.5: AI-assisted editing schemas.

Defines the request/response models for the POST /proposals/{id}/sections/{section_id}/ai-edit
endpoint. Operations are controlled enums — the client cannot submit arbitrary operation types.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class AIEditOperation(str, Enum):
    """Supported AI editing operations. Controlled set — no arbitrary instructions."""

    IMPROVE = "improve"
    REWRITE = "rewrite"
    SHORTEN = "shorten"
    EXPAND = "expand"
    PROFESSIONAL = "professional"
    GRAMMAR = "grammar"
    TONE = "tone"


class AIEditRequest(BaseModel):
    """Request body for AI-assisted section editing.

    The backend derives proposal_id and section_id from the URL path.
    organization_id and user identity come from the JWT/TenantContext.
    """

    operation: AIEditOperation
    field_key: Optional[str] = Field(
        None,
        description="Specific field within a structured section to edit. "
        "If omitted, the entire section content is processed.",
    )
    selected_text: Optional[str] = Field(
        None,
        description="User-selected text to edit. If provided, only this text "
        "is sent to the LLM. If omitted, the full field/section content is used.",
    )
    instruction: Optional[str] = Field(
        None,
        max_length=500,
        description="Optional user instruction for tone/custom editing. "
        "Only used with TONE operation or as supplementary context.",
    )

    model_config = {"extra": "forbid"}


class AIEditResponse(BaseModel):
    """Structured response from the AI editing service.

    The proposed_content is a *suggestion* — it is NOT automatically saved.
    The user must explicitly accept via the existing PATCH section endpoint.
    """

    original_content: str = Field(description="The content before AI editing")
    proposed_content: str = Field(description="The AI-generated proposed replacement")
    operation: AIEditOperation = Field(description="The operation that was performed")
    explanation: str = Field(
        default="",
        description="Brief explanation of what was changed and why",
    )
    field_key: Optional[str] = Field(
        default=None,
        description="The field key that was edited (for structured sections)",
    )

    model_config = {"extra": "forbid"}
