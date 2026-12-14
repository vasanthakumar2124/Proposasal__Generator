"""Phase 8: commercial intelligence & bid/no-bid analysis.

Deterministic, explainable orchestration over the existing pricing engine and
opportunity intelligence. Internal cost/profit/margin are analysis outputs
for the team - they must never leak into a client-facing proposal or
anonymous share link.
"""

from app.commercial.engine import run_commercial_analysis

__all__ = ["run_commercial_analysis"]