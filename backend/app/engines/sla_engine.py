from app.engines.base_engine import BaseEngine

SLA_TIERS = {
    "critical": {
        "severity": "P1 — Critical",
        "priority": "Critical",
        "description": "System down or core functionality unavailable",
        "response_time": "30 minutes",
        "resolution_time": "4 hours",
        "notification": "Phone + Email + Slack",
        "escalation": "Immediate escalation to engineering lead",
        "reporting": "Incident report within 24 hours",
    },
    "high": {
        "severity": "P2 — High",
        "priority": "High",
        "description": "Major feature impaired, no workaround",
        "response_time": "2 hours",
        "resolution_time": "8 business hours",
        "notification": "Email + Ticket",
        "escalation": "Escalation to senior engineer within 4 hours",
        "reporting": "Incident report within 48 hours",
    },
    "medium": {
        "severity": "P3 — Medium",
        "priority": "Medium",
        "description": "Non-critical feature impaired, workaround available",
        "response_time": "8 business hours",
        "resolution_time": "3 business days",
        "notification": "Ticket System",
        "escalation": "Escalation to engineering team within 2 days",
        "reporting": "Resolved in next release notes",
    },
    "low": {
        "severity": "P4 — Low",
        "priority": "Low",
        "description": "Cosmetic issues, minor bugs, feature requests",
        "response_time": "24 business hours",
        "resolution_time": "Next release cycle",
        "notification": "Ticket System",
        "escalation": "Product roadmap review",
        "reporting": "Resolved in next release notes",
    },
}

AMC_COVERED = [
    "L1/L2/L3 incident triage and defect resolution across production modules",
    "Security patches, OS/runtime vulnerability remediation, and dependency updates",
    "Quarterly database index tuning, backup restore drills, and log archival review",
    "Automated uptime/SLA compliance reporting and monthly governance review",
]

AMC_EXCLUDED = [
    "Third-party SaaS, map API, SMS gateway, or cloud hosting pass-through charges",
    "New major feature modules or schema overhauls outside approved SRS/change requests",
    "Physical field hardware replacement, local ISP outages, or client workstation issues",
    "Data corruption caused by unauthorized direct database edits outside the application",
]

PREEMPTIVE_CONTROLS = [
    "Synthetic health probes checking API, database, and ingestion latency every 60 seconds",
    "Automated circuit breakers and retry queues preventing upstream API spikes from cascading",
    "Pre-emptive threshold alerts at 75% CPU/disk/quota before SLA breach windows occur",
]


class SLAEngine(BaseEngine):
    name = "sla"

    def run(self, context: dict) -> dict:
        complexity = (context.get("industry_data") or {}).get("complexity", "medium")
        compliance = (context.get("industry_data") or {}).get("compliance_requirements", [])
        project_scale = str(context.get("project_scale") or "").strip().lower()
        pricing_tier = str((context.get("pricing_data") or {}).get("pricing_tier") or "").strip().lower()
        budget_range = str(context.get("budget_range") or "").strip().lower()
        budget_amt = context.get("budget_amount")
        currency = str(context.get("currency") or "INR").upper()
        is_lean = (
            project_scale == "lean"
            or pricing_tier == "basic"
            or (budget_range == "low" and not budget_amt)
            or (
                budget_amt is not None
                and ((currency == "INR" and int(budget_amt) <= 600_000) or (currency == "USD" and int(budget_amt) <= 12_000))
            )
        )
        include_credits = bool(context.get("include_service_credits"))
        has_compliance = len(compliance) > 0

        # Lean / basic proposals must keep business-hours SLA targets consistent
        # with the Basic 8x5 support plan — domain compliance tags never upgrade
        # a small-budget engagement into an enterprise 24x7 SLA.
        if is_lean:
            lean_tiers = [
                {
                    "priority": "critical",
                    "severity": "P1 — Critical",
                    "description": "Production application down or core business workflows unavailable",
                    "response_time": "Within 4 business hours",
                    "resolution_time": "8 business hours",
                    "notification": "Email + Phone",
                    "escalation": "Escalation to Tech Lead",
                    "reporting": "Incident summary upon resolution",
                },
                {
                    "priority": "high",
                    "severity": "P2 — High",
                    "description": "Major feature degraded with manual workaround available",
                    "response_time": "8 business hours",
                    "resolution_time": "2 business days",
                    "notification": "Email + Ticket",
                    "escalation": "Assigned developer queue",
                    "reporting": "Monthly maintenance summary",
                },
                {
                    "priority": "medium",
                    "severity": "P3 — Medium",
                    "description": "Non-critical bug, email inquiry, or minor UI adjustment",
                    "response_time": "Within 1 business day",
                    "resolution_time": "3 business days",
                    "notification": "Email + Ticket",
                    "escalation": "Scheduled sprint backlog",
                    "reporting": "Next release notes",
                },
            ]
            result = {
                "uptime_guarantee": "99.5%",
                "commitment_label": "Target",
                "support_window": "8x5 (Business Hours)",
                "sla_tiers": lean_tiers,
                "amc_covered": [
                    "Bug fixes and defect triage across live web modules",
                    "Framework, runtime, and dependency security updates",
                    "Automated daily database backups and uptime checks",
                ],
                "amc_excluded": [
                    "Third-party domain, cloud hosting, SMS, or payment gateway fees",
                    "New feature modules or major redesigns outside agreed scope",
                    "Direct database modifications or configuration edits performed outside the application",
                ],
                "preemptive_controls": [
                    "Automated HTTP uptime monitoring with instant email alerts",
                    "Automated daily database backups with 7-day point-in-time recovery",
                ],
                "maintenance_windows": {
                    "standard": "Sundays 2:00 AM - 4:00 AM IST",
                    "emergency": "Immediate with 2-hour notice for security patches",
                    "notice_period": "3 days for scheduled maintenance",
                },
                "compliance_sla": has_compliance,
                "reporting": "Monthly uptime & maintenance summary",
            }
            if include_credits:
                result["service_credits"] = {
                    "below_99.5%": "10% monthly credit",
                    "below_99.0%": "25% monthly credit",
                }
            return result

        is_enterprise_sla = pricing_tier in ("premium", "enterprise") or complexity in ("high", "very_high")
        uptime_target = "99.95%" if complexity in ("high", "very_high") else "99.9%"

        result = {
            "uptime_guarantee": uptime_target,
            "commitment_label": "Guarantee" if (is_enterprise_sla or include_credits) else "Target",
            "support_window": "24x7" if is_enterprise_sla else "12x6 (Extended Hours)",
            "sla_tiers": [{"priority": k, **v} for k, v in SLA_TIERS.items()],
            "amc_covered": list(AMC_COVERED),
            "amc_excluded": list(AMC_EXCLUDED),
            "preemptive_controls": list(PREEMPTIVE_CONTROLS),
            "maintenance_windows": {
                "standard": "Sundays 2:00 AM - 6:00 AM IST",
                "emergency": "Immediate with 2-hour notice for security patches",
                "notice_period": "7 days for scheduled maintenance",
            },
            "compliance_sla": has_compliance,
            "reporting": "Monthly SLA compliance report with uptime statistics",
        }
        if is_enterprise_sla or include_credits:
            result["service_credits"] = {
                "below_99.9%": "10% monthly credit",
                "below_99.5%": "25% monthly credit",
                "below_99.0%": "50% monthly credit",
            }
        return result
