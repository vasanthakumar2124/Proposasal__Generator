import re

from app.config.constants import format_currency, resolve_currency
from app.config.settings import settings
from app.engines.base_engine import BaseEngine

INR_HOURLY_RATES = {
    "project_manager": 2200,
    "solution_architect": 2600,
    "frontend_dev": 1500,
    "backend_dev": 1800,
    "uiux_designer": 1400,
    "qa_engineer": 1200,
    "devops_engineer": 2000,
    "ai_engineer": 2800,
    "data_engineer": 2200,
    "security_engineer": 2600,
}

INR_TIER_PRICING = {
    "basic": {"one_time": 150000, "monthly": 15000, "support_hours": 10},
    "standard": {"one_time": 450000, "monthly": 35000, "support_hours": 30},
    "premium": {"one_time": 1200000, "monthly": 75000, "support_hours": 60},
    "enterprise": {"one_time": 2500000, "monthly": 150000, "support_hours": 120},
}

HOURLY_RATES = {
    "project_manager": 85,
    "solution_architect": 95,
    "frontend_dev": 65,
    "backend_dev": 75,
    "uiux_designer": 60,
    "qa_engineer": 55,
    "devops_engineer": 80,
    "ai_engineer": 100,
    "data_engineer": 85,
    "security_engineer": 95,
}

TIER_PRICING = {
    "basic": {"one_time": 5000, "monthly": 500, "support_hours": 10},
    "standard": {"one_time": 15000, "monthly": 1500, "support_hours": 30},
    "premium": {"one_time": 35000, "monthly": 3500, "support_hours": 60},
    "enterprise": {"one_time": 75000, "monthly": 7500, "support_hours": 120},
}

MODULE_EFFORT_MAPPING = {
    "core": {"hours_per_module": 80, "roles": ["project_manager", "solution_architect", "backend_dev", "frontend_dev"]},
    "advanced": {"hours_per_module": 120, "roles": ["backend_dev", "frontend_dev", "ai_engineer", "qa_engineer"]},
    "integration": {"hours_per_module": 60, "roles": ["backend_dev", "devops_engineer"]},
    "ai": {"hours_per_module": 160, "roles": ["ai_engineer", "data_engineer", "backend_dev"]},
    "mobile": {"hours_per_module": 200, "roles": ["frontend_dev", "backend_dev", "qa_engineer"]},
}

# Complexity multipliers keep numbers deterministic but module effort is not
# flat: a "very_high" project costs ~30% more per module than a "low" one.
COMPLEXITY_MULTIPLIER = {
    "low": 0.85,
    "medium": 1.0,
    "high": 1.15,
    "very_high": 1.3,
}

LEAN_ROLES = ["frontend_dev", "backend_dev", "uiux_designer", "qa_engineer"]
INR_LEAN_SETUP_BASE = 45000
USD_LEAN_SETUP_BASE = 1000

_EFFORT_KEYS = sorted(MODULE_EFFORT_MAPPING.keys(), key=len, reverse=True)


def _coerce_positive_int(value) -> int | None:
    if value in (None, "", False):
        return None
    try:
        n = int(round(float(str(value).replace(",", "").strip())))
        return n if n > 0 else None
    except (TypeError, ValueError):
        return None


class PricingEngine(BaseEngine):
    name = "pricing"

    def run(self, context: dict) -> dict:
        modules = (context.get("module_data") or {}).get("modules", [])
        features = (context.get("feature_data") or {}).get("recommended_features", [])
        industry_data = context.get("industry_data") or {}
        complexity = industry_data.get("complexity", "medium")
        core_features = context.get("core_features") or []

        currency = resolve_currency(context.get("currency") or settings.DEFAULT_CURRENCY)
        base_rates = dict(INR_HOURLY_RATES if currency == "INR" else HOURLY_RATES)
        custom_rates = context.get("hourly_rates")
        if isinstance(custom_rates, dict):
            for role, rate in custom_rates.items():
                key = str(role).strip().lower().replace(" ", "_")
                try:
                    val = float(rate)
                except (TypeError, ValueError):
                    continue
                if val > 0:
                    base_rates[key] = int(round(val))
        active_rates = base_rates
        tier_table = INR_TIER_PRICING if currency == "INR" else TIER_PRICING

        budget_amount = _coerce_positive_int(context.get("budget_amount"))
        budget_range = str(context.get("budget_range") or "").strip().lower()
        project_scale = str(context.get("project_scale") or "").strip().lower()
        is_lean = (
            project_scale == "lean"
            or (budget_range == "low" and budget_amount is None)
            or (
                budget_amount is not None
                and ((currency == "INR" and budget_amount <= 600_000) or (currency == "USD" and budget_amount <= 12_000))
            )
        )

        tier = self._determine_tier(
            features,
            complexity,
            modules=modules,
            core_features=core_features,
            industry_data=industry_data,
            budget_amount=budget_amount,
            currency=currency,
            budget_range=budget_range,
            project_scale=project_scale,
        )
        tier_pricing = tier_table[tier]

        hours_override = 36 if (is_lean and budget_amount is None) else None
        base_cost, breakdown = self._calculate_effort_cost(
            modules,
            complexity,
            rates=active_rates,
            lean_mode=is_lean,
            hours_override=hours_override,
        )

        if budget_amount is not None:
            setup_cap = tier_pricing["one_time"]
            setup_cost = min(setup_cap, round(budget_amount * 0.2)) if is_lean else setup_cap
            candidate_total = setup_cost + base_cost
            if candidate_total > budget_amount and breakdown:
                base_cost, breakdown, setup_cost = self._fit_breakdown_to_budget(
                    breakdown,
                    budget_amount=budget_amount,
                    max_setup=setup_cap,
                    currency=currency,
                )
                budget_fit_status = "fitted_to_budget"
            else:
                budget_fit_status = "within_budget"
            one_time = setup_cost + base_cost
        elif is_lean:
            setup_cost = INR_LEAN_SETUP_BASE if currency == "INR" else USD_LEAN_SETUP_BASE
            one_time = setup_cost + base_cost
            budget_fit_status = "lean_default"
        else:
            setup_cost = tier_pricing["one_time"]
            one_time = setup_cost + base_cost
            budget_fit_status = "bottom_up"

        standard_monthly = tier_pricing["monthly"] + round(base_cost * 0.015)
        if is_lean or (budget_amount is not None and tier in ("basic", "standard")):
            lean_floor = 4500 if currency == "INR" else 150
            monthly = min(standard_monthly, max(lean_floor, round(one_time * 0.025)))
        else:
            monthly = standard_monthly

        optional_modules = (context.get("module_data") or {}).get("optional_modules") or []

        result = {
            "currency": currency,
            "pricing_tier": tier,
            "tier_label": tier.capitalize(),
            "one_time_cost": one_time,
            "platform_setup_cost": setup_cost,
            "engineering_effort_cost": base_cost,
            "monthly_cost": monthly,
            "annual_cost": one_time + monthly * 12,
            "five_year_tco": one_time + monthly * 60,
            "total_effort_hours": sum(b["hours"] for b in breakdown.values()),
            "effort_breakdown": breakdown,
            "hourly_rates": active_rates,
            "support_hours_included": None if is_lean else tier_pricing["support_hours"],
            "budget_fit_status": budget_fit_status,
            "payment_options": [
                {"type": "Full Payment", "description": "100% upfront", "amount": one_time, "savings": 0},
                {"type": "Milestone Based", "description": "30% start + 40% mid + 30% completion", "amount": one_time, "savings": 0},
                {"type": "Monthly Subscription", "description": f"{format_currency(monthly, currency, '/month')} for 12 months", "amount": monthly * 12, "savings": 0},
            ],
        }
        if budget_amount is not None:
            result["budget_target"] = budget_amount
        if optional_modules:
            result["optional_phase2_modules"] = [
                m.get("name", str(m)) if isinstance(m, dict) else str(m)
                for m in optional_modules
            ]
        return result

    def _calculate_effort_cost(
        self,
        modules: list,
        complexity: str = "medium",
        rates: dict | None = None,
        lean_mode: bool = False,
        hours_override: int | None = None,
    ) -> tuple[int, dict]:
        active_rates = rates or INR_HOURLY_RATES
        total_hours = 0
        total_cost = 0
        breakdown = {}
        multiplier = COMPLEXITY_MULTIPLIER.get(complexity, 1.0)

        for module in modules:
            name = module.get("name", "")
            type_key = self._classify_module(name)
            effort = MODULE_EFFORT_MAPPING[type_key]
            base_hours = hours_override if hours_override is not None else effort["hours_per_module"]
            hours = max(8, round(base_hours * multiplier))
            roles = LEAN_ROLES if (lean_mode and type_key in ("core", "integration")) else effort["roles"]
            role_costs = [active_rates.get(r, 1500) for r in roles]
            avg_rate = round(sum(role_costs) / len(role_costs))
            cost = hours * avg_rate

            total_hours += hours
            total_cost += cost
            breakdown[module.get("name", f"Module_{len(breakdown)}")] = {
                "hours": hours,
                "hourly_rate": avg_rate,
                "cost": cost,
                "type": type_key,
            }

        return total_cost, breakdown

    @staticmethod
    def _fit_breakdown_to_budget(
        breakdown: dict,
        *,
        budget_amount: int,
        max_setup: int,
        currency: str,
    ) -> tuple[int, dict, int]:
        """Scale module hours (and rates only if needed at min-hours) to fit budget_amount cleanly."""
        target_setup = min(max_setup, round(budget_amount * 0.15))
        target_eng = max(1, budget_amount - target_setup)
        raw_eng = sum(b["cost"] for b in breakdown.values()) or 1
        ratio = target_eng / raw_eng

        fitted: dict = {}
        for name, item in breakdown.items():
            hours = max(8, round(item["hours"] * ratio))
            rate = item["hourly_rate"]
            fitted[name] = {**item, "hours": hours, "hourly_rate": rate, "cost": hours * rate}

        eng_cost = sum(b["cost"] for b in fitted.values())
        # Trim hours down (min 8h) if rounding pushed total past target_eng
        while eng_cost > budget_amount:
            reducible = [v for v in fitted.values() if v["hours"] > 8]
            if not reducible:
                break
            largest = max(reducible, key=lambda v: v["cost"])
            largest["hours"] -= 1
            largest["cost"] = largest["hours"] * largest["hourly_rate"]
            eng_cost = sum(b["cost"] for b in fitted.values())

        # If even 8h per module exceeds budget_amount, scale hourly_rate uniformly
        if eng_cost > budget_amount:
            total_hours = sum(v["hours"] for v in fitted.values()) or 1
            min_rate = 300 if currency == "INR" else 20
            uniform_rate = max(min_rate, int(budget_amount // total_hours))
            for item in fitted.values():
                item["hourly_rate"] = uniform_rate
                item["cost"] = item["hours"] * uniform_rate
            eng_cost = sum(b["cost"] for b in fitted.values())

        setup_cost = max(0, budget_amount - eng_cost)
        return eng_cost, fitted, setup_cost

    @staticmethod
    def _classify_module(name: str) -> str:
        """Word-boundary classification — 'ai' must not match 'airline', 'ai' in 'maintenance', etc."""
        lower = f" {str(name).lower().strip()} "
        for key in _EFFORT_KEYS:
            if f" {key} " in lower or lower.startswith(f"{key} "):
                return key
        return "core"

    def _determine_tier(
        self,
        features: list,
        complexity: str,
        modules: list | None = None,
        core_features: list | None = None,
        industry_data: dict | None = None,
        budget_amount: int | None = None,
        currency: str = "INR",
        budget_range: str = "",
        project_scale: str = "",
    ) -> str:
        if budget_amount is not None and budget_amount > 0:
            if currency == "USD":
                if budget_amount < 10_000:
                    return "basic"
                if budget_amount <= 35_000:
                    return "standard"
                if budget_amount <= 100_000:
                    return "premium"
                return "enterprise"
            if budget_amount < 500_000:
                return "basic"
            if budget_amount <= 1_500_000:
                return "standard"
            if budget_amount <= 4_000_000:
                return "premium"
            return "enterprise"

        if project_scale == "lean" or budget_range == "low":
            return "basic"

        signal_parts = [f.get("name", "") if isinstance(f, dict) else str(f) for f in features]
        if not features:
            signal_parts.extend(
                m.get("name", "") if isinstance(m, dict) else str(m)
                for m in (modules or [])
            )
            signal_parts.extend(str(cf) for cf in (core_features or []))
            if industry_data:
                signal_parts.append(str(industry_data.get("label", "")))
                signal_parts.extend(str(c) for c in (industry_data.get("compliance_requirements") or []))

        feature_names = " ".join(signal_parts).lower()
        has_ai = "ai" in feature_names or "ml" in feature_names
        has_advanced = any(x in feature_names for x in ["advanced", "analytics", "reporting"])
        has_enterprise = any(x in feature_names for x in ["enterprise", "compliance", "audit"])

        if has_enterprise or complexity == "very_high":
            return "enterprise"
        if has_ai and has_advanced:
            return "premium"
        if has_advanced:
            return "standard"
        return "basic"
