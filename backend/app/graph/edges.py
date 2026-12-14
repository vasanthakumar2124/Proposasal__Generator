import logging

from langgraph.graph import START, END

from app.graph.nodes import MAX_RUBRIC_RETRIES
from app.agents.writer_agent import WRITER_SECTIONS, extract_flagged_sections

logger = logging.getLogger("proposalcraft.graph.edges")

NODE_ORDER = [
    "requirement",
    "business_engines",
    "rag",
    "writer",
    "reviewer",
    "finalizer",
    "rubric_check",
]


def add_edges(graph):
    graph = add_conditional_edges(graph)
    return graph


def route_after_rubric(state: dict) -> str:
    """Quality gate: send the draft back to the writer with rubric findings
    unless it passed or the retry cap is exhausted (avoid infinite loops).
    Also does not route back when the flagged sections are not writer-owned
    (e.g. about_company comes from the finalizer), so a re-run would not help."""
    result = state.get("rubric_result") or {}
    passed = result.get("passed") if isinstance(result, dict) else True
    retries = state.get("rubric_retries", 0) or 0
    if passed or retries >= MAX_RUBRIC_RETRIES:
        return END

    issues = result.get("issues") or state.get("rubric_issues") or []
    if not (extract_flagged_sections(issues) & WRITER_SECTIONS):
        logger.info(
            "Rubric failed retry=%d but no writer-owned sections flagged; ending (%s)",
            retries, issues,
        )
        return END
    return "writer"


def add_conditional_edges(graph):
    graph.add_edge(START, "requirement")
    graph.add_edge("requirement", "business_engines")
    graph.add_edge("business_engines", "rag")
    graph.add_edge("rag", "writer")
    graph.add_edge("writer", "reviewer")
    graph.add_edge("reviewer", "finalizer")
    graph.add_edge("finalizer", "rubric_check")
    graph.add_conditional_edges(
        "rubric_check",
        route_after_rubric,
        {"writer": "writer", END: END},
    )
    return graph
