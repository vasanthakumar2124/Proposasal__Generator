"""Phase 5: requirement-intelligence engine.

Deterministic, source-supported analysis of an RFP or manual requirements into
an ``OpportunityIntelligence`` that is reviewed before proposal generation:

* ``requirements`` - strongly typed requirements + dedup + conflict detection
* ``extract`` - evaluation criteria, compliance, constraints, deliverables, timeline
* ``gaps`` - required vs nice-to-have missing information + questions
* ``risks`` - requirement/commercial/timeline risks with mitigations
* ``win_strategy`` - opportunity strategy grounded in knowledge + coverage
* ``scores`` - heuristic readiness score + the generation gate
* ``engine`` - the orchestrator that assembles the full analysis
"""

from app.intelligence.engine import build_opportunity_intelligence

__all__ = ["build_opportunity_intelligence"]