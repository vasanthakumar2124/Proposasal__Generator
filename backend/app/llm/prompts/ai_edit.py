from typing import Optional

from app.schemas.ai_edit import AIEditOperation

OPERATION_INSTRUCTIONS: dict[AIEditOperation, str] = {
    AIEditOperation.IMPROVE: (
        "Improve the clarity, flow, and persuasiveness of the text while preserving "
        "all factual details, numbers, and scope commitments."
    ),
    AIEditOperation.REWRITE: (
        "Rewrite the text with fresh, well-structured phrasing while keeping the exact "
        "meaning, facts, and deliverables intact."
    ),
    AIEditOperation.SHORTEN: (
        "Make the text more concise and direct by removing redundancy while preserving "
        "every key requirement, metric, and commitment."
    ),
    AIEditOperation.EXPAND: (
        "Expand the text with helpful elaboration, clearer rationale, and concrete "
        "implementation context without inventing unsupported claims or pricing."
    ),
    AIEditOperation.PROFESSIONAL: (
        "Elevate the text to an executive, polished B2B proposal register with clear "
        "business value and authoritative phrasing."
    ),
    AIEditOperation.GRAMMAR: (
        "Fix all spelling, grammar, punctuation, and syntax errors while keeping the "
        "original wording, tone, and meaning unchanged."
    ),
    AIEditOperation.TONE: (
        "Adjust the tone and voice of the text according to the user's tone instruction "
        "while keeping all factual content intact."
    ),
}


def build_ai_edit_prompt(
    operation: AIEditOperation,
    content: str,
    section_label: str = "",
    instruction: Optional[str] = None,
) -> str:
    """Build a controlled JSON-returning prompt for AI-assisted section editing."""
    op_instruction = OPERATION_INSTRUCTIONS[operation]
    parts = [
        "You are an expert B2B proposal editor.",
        f"OPERATION: {operation.value.upper()}",
        f"GOAL: {op_instruction}",
    ]
    if section_label and section_label.strip():
        parts.append(f"SECTION: {section_label.strip()}")
    if instruction and instruction.strip():
        label = "TONE INSTRUCTION" if operation == AIEditOperation.TONE else "ADDITIONAL INSTRUCTION"
        parts.append(f"{label}: {instruction.strip()}")

    parts.extend(
        [
            "",
            "CONTENT TO EDIT:",
            content,
            "",
            'Return ONLY a valid JSON object with keys "proposed_content" (string) and "explanation" (short string describing what changed).',
        ]
    )
    return "\n".join(parts)
