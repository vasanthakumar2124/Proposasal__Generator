"""Phase 8: commercial intelligence configuration.

Cartesian default weights/thresholds live in ``app.schemas.commercial`` as
the single documented source of truth. This module provides loading/extending
so an org can override them, with full validation against the schema.
"""

from typing import Optional

from app.schemas.commercial import CommercialConfig

DEFAULT_CONFIG = CommercialConfig()
CONFIG_VERSION = 1


def load_config(custom: Optional[dict] = None) -> CommercialConfig:
    """Build a validated config from an optional partial override dict.

    ``custom`` may contain any of: weights (full dict that must sum to 1),
    margin_floor_pct, bid_threshold, no_bid_threshold. Version is always the
    current config version so stored analyses remain reproducible.
    """
    if not custom:
        return DEFAULT_CONFIG
    merged = DEFAULT_CONFIG.model_dump()
    for key in ("weights",):
        if key in custom and isinstance(custom[key], dict):
            merged[key] = dict(custom[key])
    for key in ("margin_floor_pct", "bid_threshold", "no_bid_threshold"):
        if key in custom and custom[key] is not None:
            merged[key] = custom[key]
    merged["version"] = CONFIG_VERSION
    return CommercialConfig(**merged)