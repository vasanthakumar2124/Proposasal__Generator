import json

from app.agents.writer_agent import WriterAgent
from app.llm.prompts import WRITER_BATCHES


class FakeLLM:
    def __init__(self):
        self.calls = []

    def generate_json(self, prompt, complexity="simple", max_tokens=2048):
        self.calls.append(prompt)
        if '"executive_summary": {' in prompt:
            return {
                "executive_summary": {"business_overview": "one"},
                "client_understanding": {"business_overview": "two"},
                "requirement_analysis": {"functional_requirements": ["three"]},
            }
        if '"proposed_solution": {' in prompt:
            return {
                "proposed_solution": {"overview": "four"},
                "security": {"authentication": "five"},
                "terms": {"confidentiality": "six"},
            }
        return {"conclusion": {"summary": "seven"}}


class TestWriterAgentBatching:
    def setup_method(self):
        self.llm = FakeLLM()
        self.agent = WriterAgent(self.llm)

    def _state(self, **overrides):
        state = {
            "requirements": {
                "domain": "custom",
                "project_type": "web_app",
                "description": "A car marketplace with listings, search, and messaging.",
                "core_features": ["listings", "search"],
            },
            "business_context": {
                "module_data": {"modules": [{"name": "Listings"}]},
                "tech_stack_data": {"technology_stack": {"frontend": [{"name": "React 19"}]}},
                "pricing_data": {"one_time_cost": 50000},
                "timeline_data": {"phases": [{"name": "Discovery", "duration_weeks": 2}]},
                "diagram_data": {"workflow_svg": "HUGESVG" * 1000},
            },
            "rubric_issues": [],
            "rubric_retries": 0,
        }
        state.update(overrides)
        return state

    def test_all_batches_merged_into_single_draft(self):
        result = self.agent.run(self._state())
        draft = result["proposal_draft"]
        assert set(draft.keys()) == {
            "executive_summary",
            "client_understanding",
            "requirement_analysis",
            "proposed_solution",
            "security",
            "terms",
            "conclusion",
        }
        assert draft["conclusion"]["summary"] == "seven"

    def test_three_llm_calls_issued(self):
        self.agent.run(self._state())
        assert len(self.llm.calls) == len(WRITER_BATCHES)

    def test_context_filtered_to_grounding_keys(self):
        self.agent.run(self._state())
        # diagram SVGs must never reach the writer prompt (token waste)
        assert "HUGESVG" not in self.llm.calls[0]
        assert "React 19" in self.llm.calls[0] or "module_data" in self.llm.calls[0]

    def test_rubric_issues_injected_on_retry(self):
        issues = ["executive_summary: 30 words (min 120)", "Missing sections: ['security']"]
        result = self.agent.run(self._state(rubric_issues=issues, rubric_retries=1))
        assert result["proposal_draft"]
        last_prompt = self.llm.calls[-1]
        assert "fix them specifically" in last_prompt
        assert "executive_summary: 30 words" in last_prompt

    def test_no_issues_no_rubric_section(self):
        self.agent.run(self._state())
        assert "fix them specifically" not in self.llm.calls[0]

    def test_parse_failure_does_not_kill_other_batches(self):
        class PartialLLM(FakeLLM):
            def generate_json(self, prompt, complexity="simple", max_tokens=2048):
                self.calls.append(prompt)
                if '"executive_summary": {' in prompt:
                    return {"raw_response": "not json", "_parse_error": "boom"}
                return super().generate_json(prompt)

        agent = WriterAgent(PartialLLM())
        result = agent.run(self._state())
        draft = result["proposal_draft"]
        assert "executive_summary" not in draft
        assert "proposed_solution" in draft
        assert "conclusion" in draft

    def test_parse_failure_retried_once_with_strict_instruction(self):
        class FlakyLLM(FakeLLM):
            def __init__(self):
                super().__init__()
                self.fail_once = True

            def generate_json(self, prompt, complexity="simple", max_tokens=2048):
                self.calls.append(prompt)
                if self.fail_once and '"executive_summary": {' in prompt:
                    self.fail_once = False
                    return {"raw_response": "not json", "_parse_error": "boom"}
                return super().generate_json(prompt)

        llm = FlakyLLM()
        agent = WriterAgent(llm)
        result = agent.run(self._state())
        draft = result["proposal_draft"]
        assert "executive_summary" in draft
        assert any("CRITICAL: The previous output was not valid JSON" in p for p in llm.calls)

    def test_tiered_complexity_and_compact_context_per_batch(self):
        recorded = []

        class RecordingLLM(FakeLLM):
            def generate_json(self, prompt, complexity="simple", max_tokens=2048):
                recorded.append((complexity, max_tokens, prompt))
                return super().generate_json(prompt, complexity=complexity, max_tokens=max_tokens)

        agent = WriterAgent(RecordingLLM())
        agent.run(self._state())
        assert len(recorded) == 3
        assert recorded[0][0] == "medium" and recorded[0][1] == 3072
        assert recorded[1][0] == "medium" and recorded[1][1] == 3072
        assert recorded[2][0] == "simple" and recorded[2][1] == 1536
        assert '{"domain":"custom"' in recorded[0][2]

    def test_pruned_engine_keys_excluded_from_writer_context(self):
        from app.agents.context_packager import CTX_KEYS_BY_BATCH
        from app.agents.writer_agent import WRITER_CONTEXT_ALLOWLIST

        pruned = {"feature_data", "automation_data", "integration_data", "commercial_data", "template_data"}
        assert pruned.isdisjoint(WRITER_CONTEXT_ALLOWLIST)
        for keys in CTX_KEYS_BY_BATCH.values():
            assert pruned.isdisjoint(keys)

        state = self._state()
        state["business_context"]["commercial_data"] = {"secret_pruned_key": "SHOULD_NOT_APPEAR"}
        state["business_context"]["feature_data"] = {"recommended_features": [{"name": "PRUNED_FEATURE"}]}
        self.agent.run(state)
        for prompt in self.llm.calls:
            assert "SHOULD_NOT_APPEAR" not in prompt
            assert "PRUNED_FEATURE" not in prompt

    def test_writer_scrubs_internal_context_keys_from_llm_output(self):
        class LeakyLLM(FakeLLM):
            def generate_json(self, prompt, complexity="simple", max_tokens=2048):
                self.calls.append(prompt)
                if '"proposed_solution": {' in prompt:
                    return {
                        "proposed_solution": {"architecture": "Uses tech_stack_data and module_data components."},
                        "security": {"authentication": "JWT"},
                        "terms": {"confidentiality": "Standard"},
                    }
                return super().generate_json(prompt, complexity=complexity, max_tokens=max_tokens)

        agent = WriterAgent(LeakyLLM())
        draft = agent.run(self._state())["proposal_draft"]
        arch = draft["proposed_solution"]["architecture"]
        assert "tech_stack_data" not in arch
        assert "module_data" not in arch
        assert "the recommended technology stack" in arch
        assert "the planned module scope" in arch

    def test_writer_routes_real_llm_client_via_gemini_writer_chain(self):
        from app.llm.models import WRITER_PROVIDER_CHAIN

        seen = []

        class ChainAwareLLM(FakeLLM):
            def generate_json(self, prompt, complexity="simple", max_tokens=2048, preferred_providers=None):
                seen.append(preferred_providers)
                return super().generate_json(prompt, complexity=complexity, max_tokens=max_tokens)

        agent = WriterAgent(ChainAwareLLM())
        agent.run(self._state())
        assert seen
        assert all(p == WRITER_PROVIDER_CHAIN for p in seen)
