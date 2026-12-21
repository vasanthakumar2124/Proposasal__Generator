"""Deterministic extraction of numeric budget, timeline, and scale constraints.

Parses real numbers and Indian/international units (Lakhs, Crores, L, Cr, K,
INR/Rs/₹, USD/$, weeks, months, days) from free-form client prompts, RFP briefs,
and review clarification answers so downstream engines scale dynamically instead
of falling back to static mid/enterprise defaults.
"""

from __future__ import annotations

from datetime import date
import re
from typing import Any


_NON_DELIVERY_TIMELINE_SUFFIX_RE = re.compile(
    r"^\s*(?:of\s+)?(?:o&m|operations?\s*(?:&|and)\s*maintenance|maintenance|support|"
    r"tco|warranty|validity|retention|audit|experience|active|lock[- ]?in)\b",
    re.I,
)
_HISTORICAL_PREFIX_RE = re.compile(
    r"\b(?:last|past|prior|previous|over\s+the\s+last|minimum\s+of|active\s+for)\s*$",
    re.I,
)

# Budget patterns with explicit currency or magnitude markers (avoids matching years, SLAs, counts).
_BUDGET_INR_SYMBOL_UNIT_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)\s*(crores?|crs?|cr\.?|lakhs?|laks?|lacs?|l\b|k\b)?",
    re.I,
)
_BUDGET_INR_UNIT_FIRST_RE = re.compile(
    r"\b([\d,]+(?:\.\d+)?)\s*(crores?|crs?|cr\.?|lakhs?|laks?|lacs?|l\b)\s*(?:budget|rupees|inr|rs\.?)?",
    re.I,
)
_BUDGET_USD_RE = re.compile(
    r"(?:\$|usd\s*)([\d,]+(?:\.\d+)?)\s*(m\b|million|k\b)?",
    re.I,
)
_BUDGET_KEYWORD_NUMBER_RE = re.compile(
    r"(?:budget|estimated\s+(?:cost|value|contract\s+value)|cost|price)\s*(?:is|of|around|approx\.?|up\s*to|:|-)?\s*"
    r"(?:₹|rs\.?|inr|\$|usd)?\s*([\d,]+(?:\.\d+)?)\s*(crores?|crs?|cr\.?|lakhs?|laks?|lacs?|l\b|m\b|k\b)?",
    re.I,
)

_DURATION_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(weeks?|wks?|wk|months?|mos?|mnths?|days?|years?|yrs?)\b",
    re.I,
)
_ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_TARGET_DEADLINE_HINTS = (
    "go-live",
    "go live",
    "launch",
    "delivery",
    "completion",
    "final",
    "handover",
    "production",
)


def _to_float(raw: str | None) -> float | None:
    if not raw:
        return None
    cleaned = str(raw).replace(",", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def _unit_multiplier(unit: str | None) -> int:
    u = (unit or "").strip().lower().rstrip(".")
    if u in ("crore", "crores", "cr", "crs"):
        return 10_000_000
    if u in ("lakh", "lakhs", "lak", "laks", "lac", "lacs", "l"):
        return 100_000
    if u in ("m", "million"):
        return 1_000_000
    if u == "k":
        return 1_000
    return 1


def _classify_budget_range(amount: int, currency: str) -> str:
    if currency == "USD":
        if amount < 10_000:
            return "low"
        if amount <= 35_000:
            return "mid"
        if amount <= 100_000:
            return "high"
        return "premium"
    if amount < 500_000:
        return "low"
    if amount <= 1_500_000:
        return "mid"
    if amount <= 4_000_000:
        return "high"
    return "premium"


def parse_budget_constraint(text: str, default_currency: str | None = None) -> dict[str, Any]:
    """Extract numeric budget amount, currency, and normalized budget_range from text."""
    raw = str(text or "").strip()
    if not raw:
        return {"budget_amount": None, "budget_currency": None, "budget_range": None}

    lowered = raw.lower()
    inferred_currency = (default_currency or "").upper() or None
    if any(tok in lowered for tok in ("₹", "inr", "rs.", "rs ", "lakh", "lak ", "laks", "lac", "crore", "rupee")):
        inferred_currency = "INR"
    elif "$" in raw or "usd" in lowered or "dollar" in lowered:
        inferred_currency = "USD"

    candidates: list[tuple[int, str, bool]] = []

    def _is_non_budget_context(match_start: int) -> bool:
        line_start = raw.rfind("\n", 0, match_start) + 1
        ctx_start = max(line_start, match_start - 45)
        ctx = raw[ctx_start:match_start].lower()
        return any(
            skip in ctx
            for skip in ("emd", "earnest money", "penalty", "liquidated", "bid security", "turnover")
        )

    for m in _BUDGET_KEYWORD_NUMBER_RE.finditer(raw):
        if _is_non_budget_context(m.start()):
            continue
        val = _to_float(m.group(1))
        if val is None or val <= 0:
            continue
        amt = round(val * _unit_multiplier(m.group(2)))
        cur = inferred_currency or ("USD" if "$" in m.group(0) or "usd" in m.group(0).lower() else "INR")
        if amt >= 500:
            candidates.append((amt, cur, True))

    for m in _BUDGET_USD_RE.finditer(raw):
        if _is_non_budget_context(m.start()):
            continue
        val = _to_float(m.group(1))
        if val is None or val <= 0:
            continue
        amt = round(val * _unit_multiplier(m.group(2)))
        if amt >= 500:
            candidates.append((amt, "USD", False))

    for m in _BUDGET_INR_SYMBOL_UNIT_RE.finditer(raw):
        if _is_non_budget_context(m.start()):
            continue
        val = _to_float(m.group(1))
        if val is None or val <= 0:
            continue
        mult = _unit_multiplier(m.group(2))
        amt = round(val * mult)
        if amt >= 5_000:
            candidates.append((amt, "INR", False))

    for m in _BUDGET_INR_UNIT_FIRST_RE.finditer(raw):
        if _is_non_budget_context(m.start()):
            continue
        unit = (m.group(2) or "").lower()
        # Only treat bare "L" (without lakh/crore) as lakh when budget/currency context exists.
        if unit == "l" and not any(
            k in lowered for k in ("budget", "₹", "rs", "inr", "cost", "price", "rupee")
        ):
            continue
        val = _to_float(m.group(1))
        if val is None or val <= 0:
            continue
        amt = round(val * _unit_multiplier(unit))
        if amt >= 10_000:
            candidates.append((amt, "INR", False))

    if candidates:
        keyword_hits = [(amt, cur) for amt, cur, is_kw in candidates if is_kw]
        if keyword_hits:
            amount, currency = keyword_hits[0]
        else:
            amount, currency, _ = candidates[0]
        return {
            "budget_amount": amount,
            "budget_currency": currency,
            "budget_range": _classify_budget_range(amount, currency),
        }

    # Qualitative-only budget phrases
    qualitative: str | None = None
    if any(k in lowered for k in ("low budget", "small budget", "tight budget", "minimal budget", "bootstrap", "startup budget")):
        qualitative = "low"
    elif any(k in lowered for k in ("mid budget", "medium budget", "moderate budget")):
        qualitative = "mid"
    elif any(k in lowered for k in ("high budget", "large budget")):
        qualitative = "high"
    elif "enterprise budget" in lowered or "premium budget" in lowered:
        qualitative = "premium"

    return {
        "budget_amount": None,
        "budget_currency": inferred_currency,
        "budget_range": qualitative,
    }


def _weeks_from_deadlines(deadlines: list | None, reference_date: date | None) -> int | None:
    if not deadlines:
        return None
    ref = reference_date or date.today()
    dated: list[tuple[date, str]] = []
    for item in deadlines:
        if not isinstance(item, dict):
            continue
        m = _ISO_DATE_RE.search(str(item.get("date") or ""))
        if not m:
            continue
        try:
            d = date.fromisoformat(m.group(1))
        except ValueError:
            continue
        if d > ref:
            dated.append((d, str(item.get("name") or "").lower()))
    if not dated:
        return None
    preferred = [d for d, name in dated if any(h in name for h in _TARGET_DEADLINE_HINTS)]
    chosen = max(preferred) if preferred else max(d for d, _ in dated)
    return max(1, round((chosen - ref).days / 7))


def parse_timeline_constraint(
    text: str,
    deadlines: list | None = None,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Extract target delivery duration in weeks and timeline_constraint from text or deadlines."""
    raw = str(text or "").strip()
    lowered = raw.lower()
    target_weeks: int | None = None
    raw_month_val: float | None = None

    for m in _DURATION_RE.finditer(raw):
        prefix = raw[max(0, m.start() - 32) : m.start()]
        suffix = raw[m.end() : m.end() + 48]
        if _NON_DELIVERY_TIMELINE_SUFFIX_RE.search(suffix) or _HISTORICAL_PREFIX_RE.search(prefix):
            continue
        val = _to_float(m.group(1))
        if val is None or val <= 0:
            continue
        unit = m.group(2).lower()
        if unit.startswith("w"):
            weeks = max(1, round(val))
        elif unit.startswith("m"):
            raw_month_val = val
            weeks = max(1, round(val * 4))
        elif unit.startswith("d"):
            weeks = max(1, round(val / 7))
        else:
            # Skip multi-year spans unless phrased as implementation duration.
            if val > 2 and "implement" not in prefix.lower():
                continue
            weeks = max(1, round(val * 52))
        if 1 <= weeks <= 104:
            target_weeks = weeks
            break
        raw_month_val = None

    if target_weeks is None:
        target_weeks = _weeks_from_deadlines(deadlines, reference_date)

    constraint: str | None = None
    if target_weeks is not None:
        if target_weeks <= 10:
            constraint = "urgent"
        elif target_weeks <= 26:
            constraint = "normal"
        else:
            constraint = "flexible"
    elif any(k in lowered for k in ("urgent", "asap", "immediately", "rush", "tight timeline", "fast track")):
        constraint = "urgent"
    elif any(k in lowered for k in ("flexible timeline", "no rush", "no fixed deadline")):
        constraint = "flexible"

    return {
        "target_duration_weeks": target_weeks,
        "target_duration_months": (
            int(round(raw_month_val))
            if (target_weeks is not None and raw_month_val is not None and float(raw_month_val).is_integer())
            else (round(float(raw_month_val), 1) if (target_weeks is not None and raw_month_val is not None) else None)
        ),
        "timeline_constraint": constraint,
    }


def derive_project_scale(
    *,
    budget_amount: int | None = None,
    budget_currency: str | None = None,
    budget_range: str | None = None,
    target_duration_weeks: int | None = None,
    core_features: list | None = None,
    domain: str = "custom",
) -> str:
    """Classify overall engagement scale as lean | standard | enterprise."""
    currency = (budget_currency or "INR").upper()
    if budget_amount and budget_amount > 0:
        if currency == "USD":
            if budget_amount <= 12_000:
                return "lean"
            if budget_amount <= 50_000:
                return "standard"
            return "enterprise"
        if budget_amount <= 600_000:
            return "lean"
        if budget_amount <= 2_500_000:
            return "standard"
        return "enterprise"

    br = (budget_range or "").strip().lower()
    if br == "low":
        return "lean"
    if br in ("high", "premium"):
        return "enterprise"

    dom = (domain or "custom").strip().lower()
    if dom in ("government", "erp", "manufacturing"):
        return "enterprise"

    if target_duration_weeks is not None:
        if target_duration_weeks <= 10:
            return "lean"
        if target_duration_weeks >= 24:
            return "enterprise"
        return "standard"

    features = core_features or []
    if not br and len(features) <= 5:
        return "lean"
    return "standard"


def parse_core_features_answer(raw: Any) -> list[str]:
    """Normalize comma/newline/semicolon/bullet core_features input into clean items."""
    if raw is None:
        return []
    if isinstance(raw, list):
        items: list[str] = []
        for entry in raw:
            items.extend(parse_core_features_answer(str(entry)))
        return items
    text = str(raw).strip()
    if not text:
        return []
    parts = re.split(r"[,;\n•▪●]+", text)
    cleaned: list[str] = []
    seen: set[str] = set()
    for part in parts:
        item = re.sub(r"^\s*(?:\d+[.)]|[-*])\s*", "", part).strip()
        if item and item.lower() not in seen:
            seen.add(item.lower())
            cleaned.append(item)
    return cleaned


def extract_constraints_from_text(
    text: str,
    *,
    deadlines: list | None = None,
    core_features: list | None = None,
    domain: str = "custom",
    default_currency: str | None = None,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Extract all budget, timeline, currency, and project_scale signals from text."""
    budget = parse_budget_constraint(text, default_currency=default_currency)
    timeline = parse_timeline_constraint(text, deadlines=deadlines, reference_date=reference_date)
    scale = derive_project_scale(
        budget_amount=budget["budget_amount"],
        budget_currency=budget["budget_currency"],
        budget_range=budget["budget_range"],
        target_duration_weeks=timeline["target_duration_weeks"],
        core_features=core_features,
        domain=domain,
    )
    return {
        **budget,
        **timeline,
        "project_scale": scale,
    }
