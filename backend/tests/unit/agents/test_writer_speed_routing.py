"""Regression tests for fast multi-provider chain ordering and parallel writer batching."""

import threading
import time

from app.agents.writer_agent import WriterAgent
from app.llm.models import RFP_PROVIDER_CHAIN, WRITER_PROVIDER_CHAIN


class _DelayedFakeLLM:
    def __init__(self, delay: float = 0.15):
        self.delay = delay
        self.calls: list[dict] = []
        self._lock = threading.Lock()

    def generate_json(self, prompt, complexity="simple", max_tokens=2048, preferred_providers=None):
        time.sleep(self.delay)
        with self._lock:
            self.calls.append({"preferred_providers": preferred_providers})
        if '"executive_summary": {' in prompt:
            return {
                "executive_summary": {"business_overview": "Summary"},
                "client_understanding": {"business_overview": "Client"},
                "requirement_analysis": {"functional_requirements": ["Req 1"]},
            }
        if '"proposed_solution": {' in prompt:
            return {
                "proposed_solution": {"overview": "Solution"},
                "security": {"authentication": "JWT"},
                "terms": {"confidentiality": "Mutual NDA"},
            }
        return {"conclusion": {"summary": "Ready"}}


def test_fast_providers_precede_gemini_in_writer_and_rfp_chains():
    assert WRITER_PROVIDER_CHAIN[-1] == ("gemini", "default")
    assert RFP_PROVIDER_CHAIN[-1] == ("gemini", "default")
    assert WRITER_PROVIDER_CHAIN[0][0] in ("groq", "nvidia")
    assert RFP_PROVIDER_CHAIN[0][0] in ("groq", "nvidia")


def test_writer_agent_runs_batches_in_parallel():
    llm = _DelayedFakeLLM(delay=0.15)
    agent = WriterAgent(llm)
    state = {
        "requirements": {
            "domain": "custom",
            "project_type": "web_app",
            "description": "Live traffic monitoring platform.",
            "core_features": ["CCTV ingestion", "Congestion alerts"],
        },
        "business_context": {
            "module_data": {"modules": [{"name": "Telemetry"}]},
        },
        "rubric_issues": [],
        "rubric_retries": 0,
    }
    t0 = time.monotonic()
    result = agent.run(state)
    elapsed = time.monotonic() - t0

    assert len(llm.calls) == 3
    assert set(result["proposal_draft"].keys()) == {
        "executive_summary",
        "client_understanding",
        "requirement_analysis",
        "proposed_solution",
        "security",
        "terms",
        "conclusion",
    }
    # 3 batches x 0.15s = 0.45s sequential; parallel completes in ~0.15s (+small overhead).
    assert elapsed < 0.38
