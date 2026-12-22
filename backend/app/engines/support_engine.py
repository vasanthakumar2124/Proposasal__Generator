from app.engines.base_engine import BaseEngine

SUPPORT_TIERS = {
    "basic": {
        "name": "Basic Support",
        "hours": "8x5 (Business Hours)",
        "response_time": "Within 4 business hours (P1 critical), within 1 business day (email/standard)",
        "channels": ["Email"],
        "included": ["Bug fixes", "Critical issue resolution", "Email support"],
        "excluded": ["Feature requests", "Training", "Customization"],
        "monthly_cost": 500,
    },
    "standard": {
        "name": "Standard Support",
        "hours": "12x6 (Extended Hours)",
        "response_time": "8 hours critical, 24 hours standard",
        "channels": ["Email", "Phone", "Ticket System"],
        "included": ["Bug fixes", "Critical issue resolution", "Email & phone support", "Quarterly health check"],
        "excluded": ["Feature requests", "Training"],
        "monthly_cost": 1500,
    },
    "premium": {
        "name": "Premium Support",
        "hours": "24x7",
        "response_time": "1 hour critical, 4 hours high, 8 hours standard",
        "channels": ["Email", "Phone", "Ticket System", "Slack/Dedicated Channel"],
        "included": ["Bug fixes", "Critical issue resolution", "24/7 support", "Monthly health check", "Dedicated account manager", "Priority feature requests"],
        "excluded": [],
        "monthly_cost": 3500,
    },
    "enterprise": {
        "name": "Enterprise Support",
        "hours": "24x7 with Named Support Engineer",
        "response_time": "30 min critical, 2 hours high, 4 hours standard",
        "channels": ["Email", "Phone", "Ticket System", "Slack/Dedicated Channel", "On-site (quarterly)"],
        "included": ["Everything in Premium", "Named support engineer", "Weekly health check", "On-site visits", "Proactive monitoring", "SLA guarantees"],
        "excluded": [],
        "monthly_cost": 7500,
    },
}


class SupportEngine(BaseEngine):
    name = "support"

    def run(self, context: dict) -> dict:
        pricing = context.get("pricing_data", {})
        sla_data = context.get("sla_data") or {}
        tier = str(pricing.get("pricing_tier") or "standard").strip().lower()
        project_scale = str(context.get("project_scale") or "").strip().lower()
        budget_amt = context.get("budget_amount")
        currency = str(pricing.get("currency") or context.get("currency") or "INR").upper()
        is_lean = (
            sla_data.get("support_window") == "8x5 (Business Hours)"
            or project_scale == "lean"
            or (
                budget_amt is not None
                and ((currency == "INR" and int(budget_amt) <= 600_000) or (currency == "USD" and int(budget_amt) <= 12_000))
            )
        )
        if is_lean and tier not in ("premium", "enterprise"):
            tier = "basic"

        if tier not in SUPPORT_TIERS:
            tier = "standard"

        recommended = dict(SUPPORT_TIERS[tier])
        if pricing.get("monthly_cost"):
            recommended["monthly_cost"] = pricing["monthly_cost"]
        if pricing.get("currency"):
            recommended["currency"] = pricing["currency"]
        all_tiers = [v for k, v in SUPPORT_TIERS.items()]

        return {
            "recommended_plan": recommended,
            "available_plans": all_tiers,
            "included_in_plan": recommended.get("included", []),
        }
