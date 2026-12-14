"""Phase 11.5: AI editing service.

Focused service that processes AI editing requests using the existing LLM
client abstraction. Returns structured output — never mutates proposal state.

The service:
- Receives section content + operation + optional instruction
- Calls the LLM with a controlled prompt
- Validates the LLM response structure
- Returns a typed AIEditResponse (proposed change, not applied)
- Does NOT write to MongoDB or modify proposal documents
"""

import logging
from typing import Optional

from app.llm.client import llm_client
from app.llm.prompts.ai_edit import build_ai_edit_prompt
from app.schemas.ai_edit import AIEditOperation, AIEditResponse

logger = logging.getLogger("proposalcraft.ai_edit")


class AIEditService:
    """Stateless service for AI-assisted content editing."""

    def __init__(self):
        self.llm = llm_client

    async def edit_content(
        self,
        operation: AIEditOperation,
        content: str,
        section_label: str = "",
        field_key: Optional[str] = None,
        instruction: Optional[str] = None,
    ) -> AIEditResponse:
        """Process an AI editing request and return a proposed change.

        Args:
            operation: The editing operation to perform
            content: The content to edit
            section_label: Section name for context
            field_key: Specific field within structured content
            instruction: Optional user instruction

        Returns:
            AIEditResponse with original and proposed content

        Raises:
            ValueError: If content is empty or LLM response is invalid
        """
        if not content or not content.strip():
            raise ValueError("Content to edit must not be empty")

        prompt = build_ai_edit_prompt(
            operation=operation,
            content=content,
            section_label=section_label,
            instruction=instruction,
        )

        try:
            response = self.llm.generate(
                prompt=prompt,
                complexity="medium",
                max_tokens=2048,
                temperature=0.4,
                use_cache=False,
            )
        except Exception as e:
            logger.error("LLM call failed for AI edit: %s", e)
            raise ValueError(f"AI service unavailable: {e}") from e

        if not response.content or not response.content.strip():
            raise ValueError("AI returned empty response")

        parsed = self._parse_and_validate(response.content)

        proposed = parsed.get("proposed_content", "").strip()
        if not proposed:
            raise ValueError("AI returned empty proposed content")

        return AIEditResponse(
            original_content=content,
            proposed_content=proposed,
            operation=operation,
            explanation=parsed.get("explanation", ""),
            field_key=field_key,
        )

    def _parse_and_validate(self, raw: str) -> dict:
        """Parse LLM JSON response and validate required fields."""
        parsed = self.llm._parse_json(raw)

        if not isinstance(parsed, dict):
            raise ValueError("AI response is not a valid JSON object")

        if "_parse_error" in parsed:
            raise ValueError(f"AI response could not be parsed: {parsed['_parse_error']}")

        if "proposed_content" not in parsed:
            raise ValueError("AI response missing required field: proposed_content")

        return parsed


ai_edit_service = AIEditService()
