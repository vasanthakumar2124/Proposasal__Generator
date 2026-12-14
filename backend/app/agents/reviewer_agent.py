import json
import logging

from app.agents.base import BaseAgent
from app.llm.prompts import REVIEWER_SYSTEM_PROMPT, PROPOSAL_REVIEWER_TEMPLATE, WRITER_BATCHES

logger = logging.getLogger("proposalcraft.agents.reviewer")

# The full proposal is too large to review in one call (16k+ tokens -> 413 on
# Groq -> slow NVIDIA fallback). Review it in the same 3 batches the writer
# generates, so every section is still reviewed in full but each call fits
# under the provider's TPM cap.
REVIEWER_MAX_TOKENS = 8000


class ReviewerAgent(BaseAgent):
    name = "reviewer_agent"

    def run(self, state: dict) -> dict:
        proposal = state.get("proposal_draft", {})
        rubric_issues = state.get("rubric_issues") or []

        if not proposal or (isinstance(proposal, dict) and "_parse_error" in proposal):
            logger.warning("No valid proposal to review, returning state unchanged")
            return {
                **state,
                "review": {
                    "review": {
                        "overall_score": 0,
                        "strengths": [],
                        "weaknesses": ["Proposal could not be generated"],
                        "clarity_score": 0,
                        "persuasiveness_score": 0,
                        "completeness_score": 0,
                        "missing_sections": ["entire proposal"],
                        "suggestions": ["Retry generation with more complete data"],
                    },
                    "improved_proposal": {},
                },
            }

        rubric_section = (
            "\n".join(f"- {i}" for i in rubric_issues)
            if rubric_issues
            else "None"
        )

        improved = {}
        review_block = None
        errors = []
        for batch in WRITER_BATCHES:
            batch_proposal = {k: proposal[k] for k in batch if k in proposal}
            if not batch_proposal:
                continue
            try:
                result = self._review_batch(batch_proposal, rubric_section)
            except Exception as e:
                logger.error("Reviewer batch %s LLM call failed: %s", batch, e)
                result = {"_parse_error": str(e)}

            if "_parse_error" in result:
                errors.append(f"{'/'.join(batch)}: {result['_parse_error']}")
                logger.error("Reviewer batch %s JSON parse error", batch)
                continue
            improved.update(result.get("improved_proposal") or {})
            if review_block is None and result.get("review"):
                review_block = result["review"]

        if not improved and errors:
            logger.error("All reviewer batches failed: %s", errors)
            return {
                **state,
                "review": {
                    "review": {
                        "overall_score": 5,
                        "strengths": [],
                        "weaknesses": ["Could not complete review"],
                        "clarity_score": 5,
                        "persuasiveness_score": 5,
                        "completeness_score": 5,
                        "missing_sections": [],
                        "suggestions": ["Manual review recommended"],
                    },
                    "improved_proposal": proposal,
                },
            }

        review = review_block or {
            "overall_score": 5,
            "strengths": [],
            "weaknesses": [],
            "clarity_score": 5,
            "persuasiveness_score": 5,
            "completeness_score": 5,
            "missing_sections": [],
            "suggestions": ["Manual review recommended"],
        }

        return {
            **state,
            "review": {
                "review": review,
                "improved_proposal": {**proposal, **improved},
            },
        }

    def _review_batch(self, batch_proposal: dict, rubric_section: str) -> dict:
        prompt = f"{REVIEWER_SYSTEM_PROMPT}\n\n{PROPOSAL_REVIEWER_TEMPLATE.format(
            proposal_json=json.dumps(batch_proposal, indent=2),
            rubric_issues_section=rubric_section,
        )}"
        return self._llm_json(prompt, complexity="medium", max_tokens=REVIEWER_MAX_TOKENS)