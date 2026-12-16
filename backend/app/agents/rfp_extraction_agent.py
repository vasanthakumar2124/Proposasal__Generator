"""Step 3: RFP extraction agent.

Parses an uploaded RFP document into structured requirements, compliance
clauses, and deadlines so the platform can build a compliance matrix and feed
the extracted requirements into generation.
"""

import logging

from app.agents.base import BaseAgent
from app.llm import llm_client
from app.llm.models import RFP_PROVIDER_CHAIN
from app.llm.prompts import RFP_SYSTEM_PROMPT, RFP_EXTRACTION_TEMPLATE

logger = logging.getLogger("proposalcraft.agents.rfp")


class RfpExtractionAgent(BaseAgent):
    name = "rfp_extraction_agent"

    def run(self, state: dict) -> dict:
        document = state.get("rfp_text", "") if isinstance(state, dict) else ""
        result = self.extract(document, fallback_title=state.get("rfp_title", "Untitled RFP") if isinstance(state, dict) else "Untitled RFP")
        return {**state, "rfp_extraction": result}

    def extract(self, document: str, fallback_title: str = "Untitled RFP") -> dict:
        if not document or not document.strip():
            return self._fallback(fallback_title)

        prompt = f"{RFP_SYSTEM_PROMPT}\n\n{RFP_EXTRACTION_TEMPLATE.format(document=document[:36000])}"
        try:
            result = self._llm_json(prompt, complexity="medium", max_tokens=6144, preferred_providers=RFP_PROVIDER_CHAIN)
        except Exception as e:
            logger.error("RFP extraction LLM call failed, using fallback: %s", e)
            return self._fallback(fallback_title)

        if "_parse_error" in result:
            logger.error("RFP extraction parse failed: %s", result["_parse_error"])
            return self._fallback(fallback_title)

        normalized = {
            "title": str(result.get("title") or fallback_title),
            "client_name": str(result.get("client_name") or ""),
            "deadlines": result.get("deadlines") or [],
            "key_requirements": result.get("key_requirements") or [],
            "compliance_clauses": result.get("compliance_clauses") or [],
            "submission_notes": result.get("submission_notes") or [],
        }
        return normalized

    def _fallback(self, title: str) -> dict:
        return {
            "title": title,
            "client_name": "",
            "deadlines": [],
            "key_requirements": [],
            "compliance_clauses": [],
            "submission_notes": [],
            "_fallback": True,
        }


rfp_extraction_agent = RfpExtractionAgent(llm_client)
