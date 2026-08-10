"""Step 4: leak-block rubric — a proposal for client X must not contain
distinctive markers (past proposal titles) belonging to client Y."""

import pytest

from app.agents.rubric_checker import (
    RubricCheckResult,
    check_client_leak,
    check_proposal,
)


def _doc_with_section(section_text: str, section_name: str = "executive_summary") -> dict:
    return {
        "sections": {
            section_name: {"text": section_text},
            "conclusion": {"summary": "We look forward to delivering this portal on schedule."},
        }
    }


class TestCheckClientLeak:
    def test_marks_section_containing_other_client_marker(self):
        doc = _doc_with_section(
            "Our delivery builds on the Helios Pharma portal win from 2023."
        )
        leaked = check_client_leak(doc, ["Helios Pharma portal", "Acme Tug Portal"])

        assert any("executive_summary" in l for l in leaked)
        assert any("Helios Pharma portal" in l for l in leaked)

    def test_no_markers_returns_empty(self):
        doc = _doc_with_section("A clean proposal with no other-client content.")
        assert check_client_leak(doc, []) == []

    def test_short_markers_are_ignored(self):
        doc = _doc_with_section("Acme ships tugs globally.")
        assert check_client_leak(doc, ["Acme"]) == []

    def test_case_insensitive_match(self):
        doc = _doc_with_section("We cite the helios pharma portal experience.")
        assert check_client_leak(doc, ["Helios Pharma Portal"])


class TestCheckProposalLeakBlock:
    def test_leak_fails_check_proposal(self):
        doc = _doc_with_section(
            "Our delivery builds on the Helios Pharma portal win from 2023."
        )
        result = check_proposal(doc, leak_markers=["Helios Pharma portal"])

        assert result.passed is False
        assert result.leak_issues

    def test_no_leak_passes_leak_check(self):
        doc = _doc_with_section("Our delivery follows an agile milestone approach.")
        result = check_proposal(doc, leak_markers=["Helios Pharma portal"])

        assert result.leak_issues == []
        assert result.passed == (not (result.missing_sections or result.placeholder_sections))

    def test_without_markers_skips_leak_check(self):
        doc = _doc_with_section("Our delivery builds on the Helios Pharma portal win.")
        result = check_proposal(doc)

        assert result.leak_issues == []

    def test_failed_sections_includes_leaked(self):
        doc = _doc_with_section("Helios Pharma portal content.", section_name="terms")
        result = check_proposal(doc, leak_markers=["Helios Pharma portal"])

        assert result.passed is False
        assert any("terms" in l for l in result.leak_issues)
