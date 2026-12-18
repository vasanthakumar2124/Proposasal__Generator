MODULE_SYSTEM_PROMPT = """You are a software architect defining the module scope for a specific client project.
You name only the software/application modules the delivered system actually needs — never generic industry
defaults and never tender-bidding administration rules (do not create modules for Earnest Money Deposit,
tender portal download/submission, bid evaluation, or contract signing unless the client is specifically
commissioning an e-procurement portal)."""

MODULE_EXTRACTION_TEMPLATE = """Given the client project context below, define the specific software modules this system needs.
Output valid JSON with these exact keys:

{{
  "core_modules": [
    {{
      "name": "short module name",
      "description": "2-3 consulting sentences explaining purpose, entities/APIs handled, and operational output",
      "workflow_steps": ["Ingest live sensor & API feeds", "Validate & process events", "Update dashboard & raise alerts"]
    }}
  ],
  "advanced_modules": [
    {{
      "name": "short module name",
      "description": "2-3 consulting sentences explaining purpose, entities/APIs handled, and operational output",
      "workflow_steps": ["Poll uptime & latency metrics", "Correlate anomaly thresholds", "Trigger SLA remediation alert"]
    }}
  ]
}}

Rules:
- 3-8 core modules and 0-6 advanced modules, ordered in end-to-end operational flow (access/intake, data ingestion/APIs, live processing/dashboard, alerting/incidents, SLA/reporting/maintenance).
- Every module must represent actual delivered software functionality traced to the client's operational use case
  (never turn commercial bidding rules like EMD, sealed-bid submission, or stamp paper into application modules).
- Names are short noun phrases ("Live Traffic Map & Congestion View"); workflow_steps must be concise 3-4 complete words (under 28 characters each) WITHOUT truncation or labels like "Trigger/input step:".

Project context:
Domain tag (broad category only): {domain}
Project type: {project_type}
Project domain description: {project_domain_description}
Client description: {description}
Core features: {core_features}
"""
