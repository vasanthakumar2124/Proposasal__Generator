"""Phase 11.5: AI editing service tests.

Covers the AIEditService class: prompt construction, LLM response parsing,
validation, and error handling. Does NOT require a running MongoDB instance.
"""

import pytest
from unittest.mock import MagicMock, patch

from app.schemas.ai_edit import AIEditOperation, AIEditRequest, AIEditResponse


class TestAIEditOperation:
    """Test the AIEditOperation enum."""

    def test_all_operations_are_valid_strings(self):
        for op in AIEditOperation:
            assert isinstance(op.value, str)
            assert op.value.islower()

    def test_operation_count(self):
        assert len(AIEditOperation) == 7

    def test_specific_operations(self):
        assert AIEditOperation.IMPROVE == "improve"
        assert AIEditOperation.REWRITE == "rewrite"
        assert AIEditOperation.SHORTEN == "shorten"
        assert AIEditOperation.EXPAND == "expand"
        assert AIEditOperation.PROFESSIONAL == "professional"
        assert AIEditOperation.GRAMMAR == "grammar"
        assert AIEditOperation.TONE == "tone"


class TestAIEditRequest:
    """Test the AIEditRequest schema."""

    def test_minimal_request(self):
        req = AIEditRequest(operation=AIEditOperation.IMPROVE)
        assert req.operation == AIEditOperation.IMPROVE
        assert req.field_key is None
        assert req.selected_text is None
        assert req.instruction is None

    def test_full_request(self):
        req = AIEditRequest(
            operation=AIEditOperation.TONE,
            field_key="business_overview",
            selected_text="Some text",
            instruction="Make it more confident",
        )
        assert req.operation == AIEditOperation.TONE
        assert req.field_key == "business_overview"
        assert req.selected_text == "Some text"
        assert req.instruction == "Make it more confident"

    def test_rejects_extra_fields(self):
        with pytest.raises(Exception):
            AIEditRequest(operation=AIEditOperation.IMPROVE, unknown_field="bad")

    def test_instruction_max_length(self):
        req = AIEditRequest(
            operation=AIEditOperation.TONE,
            instruction="x" * 500,
        )
        assert len(req.instruction) == 500


class TestAIEditResponse:
    """Test the AIEditResponse schema."""

    def test_response_fields(self):
        resp = AIEditResponse(
            original_content="Original",
            proposed_content="Proposed",
            operation=AIEditOperation.IMPROVE,
            explanation="Improved clarity",
            field_key="overview",
        )
        assert resp.original_content == "Original"
        assert resp.proposed_content == "Proposed"
        assert resp.operation == AIEditOperation.IMPROVE
        assert resp.explanation == "Improved clarity"
        assert resp.field_key == "overview"

    def test_response_defaults(self):
        resp = AIEditResponse(
            original_content="Original",
            proposed_content="Proposed",
            operation=AIEditOperation.REWRITE,
        )
        assert resp.explanation == ""
        assert resp.field_key is None

    def test_rejects_extra_fields(self):
        with pytest.raises(Exception):
            AIEditResponse(
                original_content="a",
                proposed_content="b",
                operation=AIEditOperation.GRAMMAR,
                fake_field="bad",
            )


class TestAIPromptConstruction:
    """Test prompt building from ai_edit prompts module."""

    def test_build_improve_prompt(self):
        from app.llm.prompts.ai_edit import build_ai_edit_prompt

        prompt = build_ai_edit_prompt(
            operation=AIEditOperation.IMPROVE,
            content="Test content here",
            section_label="Executive Summary",
        )
        assert "improve" in prompt.lower()
        assert "Test content here" in prompt
        assert "Executive Summary" in prompt
        assert "proposed_content" in prompt

    def test_build_tone_prompt_with_instruction(self):
        from app.llm.prompts.ai_edit import build_ai_edit_prompt

        prompt = build_ai_edit_prompt(
            operation=AIEditOperation.TONE,
            content="Some content",
            instruction="Make it more confident",
        )
        assert "TONE INSTRUCTION: Make it more confident" in prompt
        assert "Some content" in prompt

    def test_build_shorten_prompt(self):
        from app.llm.prompts.ai_edit import build_ai_edit_prompt

        prompt = build_ai_edit_prompt(
            operation=AIEditOperation.SHORTEN,
            content="Long content here",
        )
        assert "concise" in prompt.lower()
        assert "Long content here" in prompt

    def test_build_without_section_label(self):
        from app.llm.prompts.ai_edit import build_ai_edit_prompt

        prompt = build_ai_edit_prompt(
            operation=AIEditOperation.GRAMMAR,
            content="Content with erors",
        )
        assert "SECTION:" not in prompt
        assert "Content with erors" in prompt

    def test_operation_instructions_cover_all_operations(self):
        from app.llm.prompts.ai_edit import OPERATION_INSTRUCTIONS

        for op in AIEditOperation:
            assert op in OPERATION_INSTRUCTIONS
            assert len(OPERATION_INSTRUCTIONS[op]) > 0


class TestAIEditService:
    """Test the AIEditService class."""

    def test_empty_content_raises(self):
        from app.services.ai_edit_service import AIEditService

        service = AIEditService()
        with pytest.raises(ValueError, match="must not be empty"):
            import asyncio
            asyncio.run(service.edit_content(
                operation=AIEditOperation.IMPROVE,
                content="",
            ))

    def test_whitespace_only_content_raises(self):
        from app.services.ai_edit_service import AIEditService

        service = AIEditService()
        with pytest.raises(ValueError, match="must not be empty"):
            import asyncio
            asyncio.run(service.edit_content(
                operation=AIEditOperation.IMPROVE,
                content="   \n\t  ",
            ))

    @patch("app.services.ai_edit_service.llm_client")
    def test_empty_llm_response_raises(self, mock_llm):
        from app.services.ai_edit_service import AIEditService

        mock_llm.generate.return_value = MagicMock(content="", model_used="test", provider="test")
        service = AIEditService()

        with pytest.raises(ValueError, match="empty response"):
            import asyncio
            asyncio.run(service.edit_content(
                operation=AIEditOperation.IMPROVE,
                content="Some content",
            ))

    @patch("app.services.ai_edit_service.llm_client")
    def test_successful_edit(self, mock_llm):
        from app.services.ai_edit_service import AIEditService

        import json
        mock_response = MagicMock()
        mock_response.content = json.dumps({
            "proposed_content": "Improved content here",
            "explanation": "Enhanced clarity and flow",
        })
        mock_llm.generate.return_value = mock_response
        mock_llm._parse_json.return_value = {
            "proposed_content": "Improved content here",
            "explanation": "Enhanced clarity and flow",
        }

        service = AIEditService()
        import asyncio
        result = asyncio.run(service.edit_content(
            operation=AIEditOperation.IMPROVE,
            content="Original content",
            section_label="Test Section",
        ))

        assert isinstance(result, AIEditResponse)
        assert result.original_content == "Original content"
        assert result.proposed_content == "Improved content here"
        assert result.operation == AIEditOperation.IMPROVE
        assert result.explanation == "Enhanced clarity and flow"

    @patch("app.services.ai_edit_service.llm_client")
    def test_llm_error_raises_value_error(self, mock_llm):
        from app.services.ai_edit_service import AIEditService

        mock_llm.generate.side_effect = RuntimeError("Provider down")
        service = AIEditService()

        with pytest.raises(ValueError, match="AI service unavailable"):
            import asyncio
            asyncio.run(service.edit_content(
                operation=AIEditOperation.IMPROVE,
                content="Some content",
            ))

    @patch("app.services.ai_edit_service.llm_client")
    def test_empty_proposed_content_raises(self, mock_llm):
        from app.services.ai_edit_service import AIEditService

        mock_llm._parse_json.return_value = {
            "proposed_content": "",
            "explanation": "Nothing changed",
        }
        mock_response = MagicMock()
        mock_response.content = '{"proposed_content": "", "explanation": "Nothing changed"}'
        mock_llm.generate.return_value = mock_response

        service = AIEditService()
        with pytest.raises(ValueError, match="empty proposed content"):
            import asyncio
            asyncio.run(service.edit_content(
                operation=AIEditOperation.IMPROVE,
                content="Some content",
            ))

    @patch("app.services.ai_edit_service.llm_client")
    def test_missing_proposed_content_raises(self, mock_llm):
        from app.services.ai_edit_service import AIEditService

        mock_llm._parse_json.return_value = {
            "explanation": "No content field",
        }
        mock_response = MagicMock()
        mock_response.content = '{"explanation": "No content field"}'
        mock_llm.generate.return_value = mock_response

        service = AIEditService()
        with pytest.raises(ValueError, match="missing required field"):
            import asyncio
            asyncio.run(service.edit_content(
                operation=AIEditOperation.IMPROVE,
                content="Some content",
            ))

    @patch("app.services.ai_edit_service.llm_client")
    def test_parse_error_raises(self, mock_llm):
        from app.services.ai_edit_service import AIEditService

        mock_llm._parse_json.return_value = {
            "raw_response": "not json",
            "_parse_error": "Could not parse JSON",
        }
        mock_response = MagicMock()
        mock_response.content = "not json"
        mock_llm.generate.return_value = mock_response

        service = AIEditService()
        with pytest.raises(ValueError, match="could not be parsed"):
            import asyncio
            asyncio.run(service.edit_content(
                operation=AIEditOperation.IMPROVE,
                content="Some content",
            ))

    @patch("app.services.ai_edit_service.llm_client")
    def test_proposed_content_stripped(self, mock_llm):
        from app.services.ai_edit_service import AIEditService

        mock_llm._parse_json.return_value = {
            "proposed_content": "  Padded content  ",
            "explanation": "Test",
        }
        mock_response = MagicMock()
        mock_response.content = "{}"
        mock_llm.generate.return_value = mock_response

        service = AIEditService()
        import asyncio
        result = asyncio.run(service.edit_content(
            operation=AIEditOperation.IMPROVE,
            content="Original",
        ))

        assert result.proposed_content == "Padded content"

    @patch("app.services.ai_edit_service.llm_client")
    def test_field_key_passed_through(self, mock_llm):
        from app.services.ai_edit_service import AIEditService

        mock_llm._parse_json.return_value = {
            "proposed_content": "Updated",
            "explanation": "Done",
        }
        mock_response = MagicMock()
        mock_response.content = "{}"
        mock_llm.generate.return_value = mock_response

        service = AIEditService()
        import asyncio
        result = asyncio.run(service.edit_content(
            operation=AIEditOperation.IMPROVE,
            content="Original",
            field_key="business_overview",
        ))

        assert result.field_key == "business_overview"

    @patch("app.services.ai_edit_service.llm_client")
    def test_tiered_complexity_by_operation(self, mock_llm):
        import asyncio
        from app.services.ai_edit_service import AIEditService

        mock_llm._parse_json.return_value = {"proposed_content": "Updated", "explanation": "Ok"}
        mock_llm.generate.return_value = MagicMock(content="{}")
        service = AIEditService()

        asyncio.run(service.edit_content(operation=AIEditOperation.GRAMMAR, content="Fix me"))
        assert mock_llm.generate.call_args.kwargs["complexity"] == "simple"

        asyncio.run(service.edit_content(operation=AIEditOperation.IMPROVE, content="Improve me"))
        assert mock_llm.generate.call_args.kwargs["complexity"] == "medium"
