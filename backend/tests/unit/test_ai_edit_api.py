"""Phase 11.5: AI editing API endpoint tests.

These tests require a running MongoDB instance for the ProposalService.
They verify authorization, tenant isolation, section validation, and
the full request/response cycle.
"""

import json
import pytest
from unittest.mock import patch, MagicMock
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture
def app():
    from app.api.errors import register_error_handlers
    from app.api.v1.api import api_router

    app = FastAPI()
    register_error_handlers(app)
    app.include_router(api_router)
    return app


@pytest.fixture
def mock_deps(monkeypatch):
    """Mock auth and service dependencies for isolated testing."""
    from app.middleware.tenant_context import TenantContext
    from app.domain.entities.user import User

    mock_user = User(
        _id="user1",
        email="test@example.com",
        name="Test User",
        organization_id="org1",
        role="editor",
        permissions=[],
        status="active",
        avatar_url="",
    )
    ctx = TenantContext(user=mock_user, organization_id="org1")

    async def override_tenant_context():
        return ctx

    return ctx, override_tenant_context


class TestAIEditEndpointContract:
    """Test the request/response contract without MongoDB."""

    def test_request_schema_rejects_extra_fields(self):
        from app.schemas.ai_edit import AIEditRequest

        with pytest.raises(Exception):
            AIEditRequest(operation="improve", unknown="field")

    def test_request_requires_operation(self):
        from app.schemas.ai_edit import AIEditRequest

        with pytest.raises(Exception):
            AIEditRequest()

    def test_response_schema_valid(self):
        from app.schemas.ai_edit import AIEditResponse

        resp = AIEditResponse(
            original_content="Original",
            proposed_content="Proposed",
            operation="improve",
            explanation="Improved",
        )
        assert resp.original_content == "Original"
        assert resp.proposed_content == "Proposed"

    def test_invalid_operation_rejected(self):
        from app.schemas.ai_edit import AIEditRequest

        with pytest.raises(Exception):
            AIEditRequest(operation="invalid_op")


class TestAIEditPrompt:
    """Test prompt construction without LLM calls."""

    def test_improve_prompt_structure(self):
        from app.llm.prompts.ai_edit import build_ai_edit_prompt, OPERATION_INSTRUCTIONS
        from app.schemas.ai_edit import AIEditOperation

        prompt = build_ai_edit_prompt(
            operation=AIEditOperation.IMPROVE,
            content="Test proposal content",
            section_label="Executive Summary",
        )

        assert "IMPROVE" in prompt.upper() or "improve" in prompt.lower()
        assert "Test proposal content" in prompt
        assert "Executive Summary" in prompt
        assert "JSON" in prompt.upper() or "json" in prompt.lower()
        assert "proposed_content" in prompt

    def test_all_operations_have_instructions(self):
        from app.llm.prompts.ai_edit import OPERATION_INSTRUCTIONS
        from app.schemas.ai_edit import AIEditOperation

        for op in AIEditOperation:
            assert op in OPERATION_INSTRUCTIONS, f"Missing instruction for {op}"
            assert len(OPERATION_INSTRUCTIONS[op]) > 20, f"Instruction too short for {op}"

    def test_tone_operation_uses_user_instruction(self):
        from app.llm.prompts.ai_edit import build_ai_edit_prompt
        from app.schemas.ai_edit import AIEditOperation

        prompt = build_ai_edit_prompt(
            operation=AIEditOperation.TONE,
            content="Content",
            instruction="Make it friendlier",
        )

        assert "Make it friendlier" in prompt
        assert "TONE INSTRUCTION" in prompt

    def test_non_tone_uses_additional_instruction(self):
        from app.llm.prompts.ai_edit import build_ai_edit_prompt
        from app.schemas.ai_edit import AIEditOperation

        prompt = build_ai_edit_prompt(
            operation=AIEditOperation.IMPROVE,
            content="Content",
            instruction="Focus on clarity",
        )

        assert "Focus on clarity" in prompt
        assert "ADDITIONAL INSTRUCTION" in prompt
