import io
import logging
from pathlib import Path
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader

from app.config.settings import settings
from app.export.renderers.base import BaseRenderer
from app.export.renderers.common import (
    SECTION_LABELS as TOC_LABELS,
    section_order_from_rules,
)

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

    def _prepare_context(self, proposal: dict) -> dict:
        sections = proposal.get("sections", proposal)
        metadata = proposal.get("metadata", proposal.get("proposal_metadata", {}))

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
            logger.warning("WeasyPrint native libraries unavailable (%s); using ReportLab PDF fallback", e)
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

    def _render_reportlab_pdf(self, context: dict) -> bytes:
        """Pure-Python PDF fallback when GTK/WeasyPrint shared libraries are missing."""
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

        buf = io.BytesIO()
        doc = SimpleDocTemplate(
            buf,
            pagesize=A4,
            leftMargin=48,
            rightMargin=48,
            topMargin=52,
            bottomMargin=48,
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "ProposalTitle",
            parent=styles["Title"],
            fontSize=22,
            textColor=colors.HexColor("#1e3a8a"),
            spaceAfter=10,
        )
        subtitle_style = ParagraphStyle(
            "ProposalSubtitle",
            parent=styles["Normal"],
            fontSize=11,
            textColor=colors.HexColor("#475569"),
            spaceAfter=18,
        )
        heading_style = ParagraphStyle(
            "SectionHeading",
            parent=styles["Heading2"],
            fontSize=14,
            textColor=colors.HexColor("#1d4ed8"),
            spaceBefore=14,
            spaceAfter=6,
        )
        subheading_style = ParagraphStyle(
            "SubHeading",
            parent=styles["Heading4"],
            fontSize=10,
            textColor=colors.HexColor("#0f172a"),
            spaceBefore=6,
            spaceAfter=3,
        )
        body_style = ParagraphStyle(
            "BodyTextClean",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#1f2937"),
            spaceAfter=4,
        )

        story: list = []
        meta = context.get("metadata") or {}
        title = str(meta.get("proposal_title") or "Project Proposal")
        client = str(meta.get("client_name") or "").strip()
        company = str(meta.get("company_name") or "").strip()

        story.append(Paragraph(escape(title), title_style))
        meta_parts = [p for p in (f"Prepared for {client}" if client else "", f"By {company}" if company else "") if p]
        if meta_parts:
            story.append(Paragraph(escape(" | ".join(meta_parts)), subtitle_style))

        def _append_value(val, depth=0):
            if val is None or val == "":
                return
            if isinstance(val, (bool, int, float)):
                story.append(Paragraph(escape(str(val)), body_style))
                return
            if isinstance(val, str):
                stripped = val.strip()
                if not stripped:
                    return
                if "<svg" in stripped:
                    story.append(Paragraph("[Visual diagram — see interactive preview or HTML export]", body_style))
                    return
                for para in stripped.split("\n"):
                    if para.strip():
                        story.append(Paragraph(escape(para.strip()), body_style))
                return
            if isinstance(val, list):
                for item in val[:30]:
                    if isinstance(item, dict):
                        parts = [
                            f"{k.replace('_', ' ').title()}: {v}"
                            for k, v in item.items()
                            if v not in (None, "", []) and "<svg" not in str(v)
                        ]
                        if parts:
                            story.append(Paragraph(f"&bull; {escape(' — '.join(parts[:6]))}", body_style))
                    elif str(item).strip() and "<svg" not in str(item):
                        story.append(Paragraph(f"&bull; {escape(str(item).strip())}", body_style))
                return
            if isinstance(val, dict):
                for k, v in val.items():
                    if k in ("svg", "workflow_svg", "architecture_svg", "timeline_svg") or not v:
                        continue
                    if depth < 2:
                        story.append(Paragraph(escape(str(k).replace("_", " ").title()), subheading_style))
                    _append_value(v, depth + 1)

        seen: set[str] = set()
        for key in context.get("section_order") or []:
            if key in NON_TOC_SECTIONS or key == "diagrams" or key in seen:
                continue
            val = context.get(key)
            if not val:
                continue
            seen.add(key)
            label = TOC_LABELS.get(key, key.replace("_", " ").title())
            story.append(Paragraph(escape(label), heading_style))
            _append_value(val)
            story.append(Spacer(1, 6))

        if not story:
            story.append(Paragraph("Proposal Content", heading_style))

        doc.build(story)
        return buf.getvalue()


html_pdf_renderer = HTMLPDFRenderer()
