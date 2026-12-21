import base64
import logging
from pathlib import Path
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader

from app.config.constants import format_currency
from app.config.settings import settings
from app.export.normalize import _sanitize_export_data
from app.export.renderers.base import BaseRenderer
from app.export.renderers.common import (
    SECTION_LABELS as TOC_LABELS,
    section_order_from_rules,
)
from app.export.renderers.pdf_fallback import browser_html_to_pdf, render_reportlab_pdf

logger = logging.getLogger("proposalcraft.export.html_renderer")

TEMPLATE_DIR = Path(__file__).parent.parent.parent / "templates" / "pdf"

NON_TOC_SECTIONS = {"cover_page", "table_of_contents"}

TOC_RENDERED_SECTIONS = {
    "about_company", "executive_summary", "client_understanding", "requirement_analysis",
    "proposed_solution", "module_breakdown", "user_journey", "technology_stack",
    "diagrams", "timeline", "pricing", "custom_development_charges", "sla", "support",
    "terms", "deliverables", "security", "methodology", "case_studies", "team", "conclusion",
}


class HTMLPDFRenderer(BaseRenderer):
    extension = ".pdf"

    def __init__(self):
        self.env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)))
        self.env.globals["format_money"] = format_currency
        self.env.globals["format_date"] = self._human_date

    @staticmethod
    def _human_date(raw: str) -> str:
        if not raw:
            return ""
        part = str(raw).strip().split("T")[0].split(" ")[0]
        try:
            from datetime import datetime
            return datetime.strptime(part, "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")
        except ValueError:
            return str(raw)

    @staticmethod
    def _build_watermark_uri(company_name: str) -> str:
        label = escape((company_name or "CONFIDENTIAL").strip()[:32].upper())
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 520">'
            '<text x="260" y="268" text-anchor="middle" '
            'font-family="Arial,sans-serif" font-size="38" font-weight="700" '
            'fill="#1e3a8a" fill-opacity="0.045" '
            f'transform="rotate(-34 260 260)">{label}</text>'
            "</svg>"
        )
        encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        return f"data:image/svg+xml;base64,{encoded}"

    def _prepare_context(self, proposal: dict) -> dict:
        sections = _sanitize_export_data(proposal.get("sections", proposal))
        metadata = _sanitize_export_data(proposal.get("metadata", proposal.get("proposal_metadata", {})))
        pricing_currency = (sections.get("pricing") or {}).get("currency") if isinstance(sections.get("pricing"), dict) else None
        if pricing_currency and not metadata.get("currency"):
            metadata = {**metadata, "currency": pricing_currency}

        section_order = section_order_from_rules()
        include_diagrams = settings.ENABLE_DIAGRAMS_APPENDIX

        def _has_section(key: str) -> bool:
            if key == "diagrams":
                if not include_diagrams:
                    return False
                has_inline_solution = bool(sections.get("proposed_solution"))
                has_inline_timeline = bool(sections.get("timeline"))
                leftover_workflow = bool(sections.get("workflow_diagram_svg")) and not has_inline_solution
                leftover_arch = bool(sections.get("architecture_diagram_svg")) and not has_inline_solution
                leftover_timeline = bool(sections.get("timeline_diagram_svg")) and not has_inline_timeline
                return leftover_workflow or leftover_arch or leftover_timeline
            return bool(sections.get(key))

        toc_entries = [
            {"key": s, "label": TOC_LABELS.get(s, s.replace("_", " ").title())}
            for s in section_order
            if s not in NON_TOC_SECTIONS
            and s in TOC_RENDERED_SECTIONS
            and _has_section(s)
        ]

        css_path = TEMPLATE_DIR / "proposal.css"
        css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""

        return {
            "css": css,
            "metadata": metadata,
            "watermark_uri": self._build_watermark_uri(str(metadata.get("company_name") or "")),
            "toc_entries": toc_entries,
            "section_order": section_order,
            "include_diagrams_appendix": include_diagrams,
            **{k: v for k, v in sections.items() if k not in ("css", "metadata", "toc_entries", "section_order")},
        }

    def render(self, proposal: dict, output_path: str) -> str:
        context = self._prepare_context(proposal)

        template = self.env.get_template("proposal.html")
        html = template.render(**context)

        path = Path(output_path).with_suffix(".pdf")
        try:
            pdf_bytes = self._html_to_pdf(html)
            logger.info("PDF rendered via HTML+WeasyPrint to %s", path)
        except OSError as e:
            logger.warning("WeasyPrint native libraries unavailable (%s); trying headless browser PDF", e)
            pdf_bytes = self._browser_to_pdf(html)
            if pdf_bytes:
                logger.info("PDF rendered via headless browser HTML+SVG to %s", path)
            else:
                pdf_bytes = self._render_reportlab_pdf(context)
                logger.info("PDF rendered via ReportLab fallback to %s", path)
        path.write_bytes(pdf_bytes)
        return str(path)

    def render_html(self, proposal: dict) -> str:
        context = self._prepare_context(proposal)

        template = self.env.get_template("proposal.html")
        return template.render(**context)

    def _html_to_pdf(self, html: str) -> bytes:
        from weasyprint import HTML

        return HTML(string=html).write_pdf(None)

    def _browser_to_pdf(self, html: str) -> bytes | None:
        return browser_html_to_pdf(html)

    def _render_reportlab_pdf(self, context: dict) -> bytes:
        """Pure-Python SVG- and Table-aware PDF fallback when GTK & headless browser are absent."""
        return render_reportlab_pdf(context)


html_pdf_renderer = HTMLPDFRenderer()
