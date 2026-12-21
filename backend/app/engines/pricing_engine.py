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

_EFFORT_KEYS = sorted(MODULE_EFFORT_MAPPING.keys(), key=len, reverse=True)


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

        base_cost, breakdown = self._calculate_effort_cost(modules, complexity, rates=active_rates)
        tier = self._determine_tier(
            features,
            complexity,
            modules=modules,
            core_features=core_features,
            industry_data=industry_data,
        )
        tier_pricing = tier_table[tier]

        one_time = tier_pricing["one_time"] + base_cost
        monthly = tier_pricing["monthly"] + round(base_cost * 0.015)

        return {
            "currency": currency,
            "pricing_tier": tier,
            "tier_label": tier.capitalize(),
            "one_time_cost": one_time,
            "platform_setup_cost": tier_pricing["one_time"],
            "engineering_effort_cost": base_cost,
            "monthly_cost": monthly,
            "annual_cost": one_time + monthly * 12,
            "five_year_tco": one_time + monthly * 60,
            "total_effort_hours": sum(b["hours"] for b in breakdown.values()),
            "effort_breakdown": breakdown,
            "hourly_rates": active_rates,
            "support_hours_included": tier_pricing["support_hours"],
            "payment_options": [
                {"type": "Full Payment", "description": "100% upfront", "amount": one_time, "savings": 0},
                {"type": "Milestone Based", "description": "30% start + 40% mid + 30% completion", "amount": one_time, "savings": 0},
                {"type": "Monthly Subscription", "description": f"{format_currency(monthly, currency, '/month')} for 12 months", "amount": monthly * 12, "savings": 0},
            ],
        }

    def _calculate_effort_cost(
        self, modules: list, complexity: str = "medium", rates: dict | None = None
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
            hours = round(effort["hours_per_module"] * multiplier)
            role_costs = [active_rates.get(r, 1500) for r in effort["roles"]]
            avg_rate = sum(role_costs) / len(role_costs)
            cost = round(hours * avg_rate)

            total_hours += hours
            total_cost += cost
            breakdown[module.get("name", f"Module_{len(breakdown)}")] = {
                "hours": hours,
                "hourly_rate": round(avg_rate),
                "cost": cost,
                "type": type_key,
            }

        return total_cost, breakdown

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
    ) -> str:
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
