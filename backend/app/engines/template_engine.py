import logging

from app.engines.base_engine import BaseEngine

logger = logging.getLogger("proposalcraft.template_engine")

DEFAULT_TEMPLATE = {
    "sections": [
        {"key": "cover_page", "label": "Cover Page", "order": 1, "required": True, "generated_by": "system"},
        {"key": "table_of_contents", "label": "Table of Contents", "order": 2, "required": True, "generated_by": "system"},
        {"key": "about_company", "label": "About Company", "order": 3, "required": True, "generated_by": "rag"},
        {"key": "executive_summary", "label": "Executive Summary", "order": 4, "required": True, "generated_by": "llm"},
        {"key": "client_understanding", "label": "Client Understanding", "order": 5, "required": True, "generated_by": "llm"},
        {"key": "proposed_solution", "label": "Proposed Solution", "order": 6, "required": True, "generated_by": "llm"},
        {"key": "requirement_analysis", "label": "Requirement Analysis", "order": 7, "required": True, "generated_by": "llm"},
        {"key": "module_breakdown", "label": "Module Breakdown", "order": 8, "required": True, "generated_by": "system"},
        {"key": "technology_stack", "label": "Technology Stack", "order": 9, "required": True, "generated_by": "tech_stack_engine"},
        {"key": "methodology", "label": "Methodology", "order": 10, "required": False, "generated_by": "system"},
        {"key": "timeline", "label": "Timeline", "order": 11, "required": True, "generated_by": "timeline_engine"},
        {"key": "deliverables", "label": "Deliverables", "order": 12, "required": True, "generated_by": "system"},
        {"key": "pricing", "label": "Pricing", "order": 13, "required": True, "generated_by": "pricing_engine"},
        {"key": "custom_development_charges", "label": "Custom Development Charges", "order": 14, "required": False, "generated_by": "system"},
        {"key": "sla", "label": "Service Level Agreement", "order": 15, "required": True, "generated_by": "sla_engine"},
        {"key": "support", "label": "Support & Warranty", "order": 16, "required": True, "generated_by": "sla_engine"},
        {"key": "security", "label": "Security", "order": 17, "required": True, "generated_by": "llm"},
        {"key": "terms", "label": "Terms & Conditions", "order": 18, "required": True, "generated_by": "llm"},
        {"key": "case_studies", "label": "Case Studies", "order": 19, "required": False, "generated_by": "rag"},
        {"key": "team", "label": "Team", "order": 20, "required": True, "generated_by": "team_engine"},
        {"key": "conclusion", "label": "Conclusion", "order": 21, "required": True, "generated_by": "llm"},
        {"key": "diagrams", "label": "Diagrams", "order": 22, "required": False, "generated_by": "diagram_engine"},
    ],
    "styling": {
        "primary_color": "#2563eb",
        "secondary_color": "#7c3aed",
        "font_family": "Inter, sans-serif",
        "page_size": "A4",
        "cover_page_style": "professional",
    },
}


class TemplateEngine(BaseEngine):
    name = "template"

    def __init__(self):
        self.default = DEFAULT_TEMPLATE

    def run(self, context: dict) -> dict:
        template_id = context.get("template_id", "default")

        return {
            "template_id": template_id,
            "sections_config": self.default["sections"],
            "styling": {**self.default["styling"], **(context.get("branding") or {})},
            "section_order": [s["key"] for s in sorted(self.default["sections"], key=lambda x: x["order"])],
            "enabled_sections": [s for s in self.default["sections"] if s["required"] or True],
        }
