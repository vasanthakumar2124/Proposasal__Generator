"""Phase 8: reproducibility snapshot for commercial analyses.

Captures the versions that produced a result plus a canonical SHA-256 of the
inputs used, so any stored analysis can be recreated or audited later.
"""

import hashlib
import json
from datetime import datetime, timezone

from app.schemas.commercial import CommercialSnapshot

ENGINE_VERSION = "commercial-engine-1"
PRICING_VERSION = "pricing-engine-1"
ANALYSIS_VERSION = 1


def input_signature(*, user_input: dict, config_version: int) -> str:
    """Canonical signature over the received user input + config version."""
    canonical = json.dumps(
        {"user_input": user_input, "config_version": config_version},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def make_snapshot(*, user_input: dict, config_version: int) -> CommercialSnapshot:
    return CommercialSnapshot(
        analysis_version=ANALYSIS_VERSION,
        config_version=config_version,
        engine_version=ENGINE_VERSION,
        pricing_version=PRICING_VERSION,
        input_signature=input_signature(user_input=user_input, config_version=config_version),
        computed_at=datetime.now(timezone.utc).isoformat(),
    )