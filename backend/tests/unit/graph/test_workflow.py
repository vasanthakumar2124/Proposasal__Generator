import pytest
from langgraph.graph import END

from app.graph.edges import NODE_ORDER, route_after_rubric
from app.graph.workflow import build_workflow


class TestProposalWorkflow:
    def test_workflow_builds(self):
        workflow = build_workflow()
        assert workflow is not None

    def test_workflow_has_correct_nodes(self):
        workflow = build_workflow()
        expected = {"requirement", "business_engines", "rag", "writer", "finalizer", "rubric_check"}
        actual = set(workflow.nodes.keys()) - {"__start__"}
        assert actual == expected, f"Expected {expected}, got {actual}"

    def test_workflow_node_order(self):
        workflow = build_workflow()
        nodes = [n for n in workflow.nodes.keys() if n != "__start__"]
        expected = ["requirement", "business_engines", "rag", "writer", "finalizer", "rubric_check"]
        assert nodes == expected
        assert nodes == NODE_ORDER

    def test_route_after_rubric_targets_writer_only_when_writer_section_fails(self):
        assert route_after_rubric({"rubric_result": {"passed": True}, "rubric_retries": 1}) == END
        assert route_after_rubric({
            "rubric_result": {"passed": False, "issues": ["Missing sections: ['conclusion']"]},
            "rubric_retries": 1,
        }) == "writer"
        assert route_after_rubric({
            "rubric_result": {"passed": False, "issues": ["Missing sections: ['about_company']"]},
            "rubric_retries": 1,
        }) == END
        assert route_after_rubric({
            "rubric_result": {"passed": False, "issues": ["Missing sections: ['conclusion']"]},
            "rubric_retries": 2,
        }) == END
