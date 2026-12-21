"""Common render pipeline: ProposalRenderModel -> sanitized HTML.

Uses the same jinja2 template (proposal.html + proposal.css) as the
WeasyPrint PDF path, so preview is a faithful representation of the
deliverable PDF without writing any files.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from jinja2 import Environment, FileSystemLoader

from app.config.constants import format_currency
from app.export.normalize import normalize_proposal
from app.export.renderers.html_renderer import HTMLPDFRenderer
from app.schemas.render_model import ProposalRenderModel, RenderBranding
from app.render.sanitize import sanitize_svg

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates" / "pdf"

_ENV = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
    autoescape=True,
)
_ENV.globals["format_money"] = format_currency
_ENV.globals["format_date"] = HTMLPDFRenderer._human_date


def _build_branding_css(branding: RenderBranding) -> str:
    """CSS :root variable overrides derived from resolved branding."""
    lines = [
        ":root {",
        f"  --proposal-primary: {branding.primary_color};",
        f"  --proposal-secondary: {branding.secondary_color};",
        f"  --proposal-accent: {branding.accent_color};",
        f"  --proposal-font: {branding.font_family};",
        "}",
        "",
        "/* --- Phase 11.2 branding overrides --- */",
        "body { font-family: var(--proposal-font) !important; }",
        ".section h2 { color: var(--proposal-secondary) !important; border-color: var(--proposal-primary) !important; }",
        ".section h2::before { color: var(--proposal-primary) !important; }",
        ".cover-page .cover-accent { background: var(--proposal-primary) !important; }",
        ".cover-title { color: var(--proposal-secondary) !important; }",
        ".toc h2 { color: var(--proposal-secondary) !important; border-color: var(--proposal-primary) !important; }",
        ".toc .toc-section { color: var(--proposal-secondary) !important; }",
        "th { background: var(--proposal-secondary) !important; color: #ffffff !important; }",
        ".cta-box { background: var(--proposal-primary) !important; }",
    ]
    return "\n".join(lines)


def _build_page_css(page_size: str, margins_mm: dict[str, int]) -> str:
    """Build @page CSS from ProposalDocument page settings."""
    size = page_size or "A4"
    top = margins_mm.get("top", 20)
    bottom = margins_mm.get("bottom", 20)
    left = margins_mm.get("left", 18)
    right = margins_mm.get("right", 18)

    return f"""@page {{
  size: {size};
  margin: {top}mm {right}mm {bottom}mm {left}mm;
  @top-left {{
    content: element(header_left);
    font-size: var(--fs-header-footer);
    color: #888;
    vertical-align: bottom;
    margin-bottom: 6mm;
  }}
  @top-right {{
    content: element(header_right);
    font-size: var(--fs-header-footer);
    color: #888;
    vertical-align: bottom;
    margin-bottom: 6mm;
  }}
  @bottom-center {{
    content: "Page " counter(page) " of " counter(pages);
    font-size: var(--fs-header-footer);
    color: #999;
  }}
}}
"""


def _build_header_footer_css(header: dict, footer: dict) -> str:
    """Build CSS to show/hide running headers and footers based on
    ProposalDocument header/footer settings."""
    lines = []
    header_show = header.get("show", True)
    footer_show = footer.get("show", True)
    footer_page_numbers = footer.get("show_page_numbers", True)

    if not header_show:
        lines.append(".running-header-left { display: none !important; }")
        lines.append(".running-header-right { display: none !important; }")

    if not footer_show or not footer_page_numbers:
        lines.append("""@page {
  @top-left { content: none !important; }
  @top-right { content: none !important; }
  @bottom-center { content: none !important; }
}""")

    if not footer_show and not footer_page_numbers:
        lines.append(".footer-note { display: none !important; }")

    return "\n".join(lines)


def _build_cover_css(accent_style: str) -> str:
    """Apply cover accent style from ProposalDocument."""
    if accent_style == "line":
        return ".cover-accent { width: 80px; height: 4px; background: var(--proposal-primary, #1a56db) !important; margin: 0 auto 30px; border-radius: 2px; }\n"
    elif accent_style == "gradient":
        return ".cover-accent { width: 100%; height: 6px; background: linear-gradient(90deg, var(--proposal-primary, #1a56db), var(--proposal-accent, #d97706)) !important; margin: 0 auto 30px; }\n"
    elif accent_style == "none":
        return ".cover-accent { display: none !important; }\n"
    else:
        # "bar" or default
        return ".cover-accent { width: 80px; height: 4px; background: var(--proposal-primary, #1a56db) !important; margin: 0 auto 30px; border-radius: 2px; }\n"


def _build_theme_css(theme: str) -> str:
    """Apply theme-specific CSS overrides."""
    if theme == "modern":
        return "body { line-height: 1.75 !important; }\n.section h2 { font-weight: 800 !important; letter-spacing: -0.5px !important; }\n.cover-title { letter-spacing: 3px !important; }\n"
    elif theme == "minimal":
        return "body { line-height: 1.5 !important; color: #444 !important; }\n.section h2 { border-bottom-width: 1px !important; }\n.cover-page { padding: 120px 40px 40px !important; }\n"
    elif theme == "bold":
        return ".section h2 { font-size: 19pt !important; font-weight: 800 !important; }\n.cover-title { font-size: 34pt !important; font-weight: 800 !important; }\n"
    return ""


def _diagram_keys() -> tuple[str, ...]:
    return ("workflow_diagram_svg", "architecture_diagram_svg", "timeline_diagram_svg")


def _sanitize_diagrams(sections: dict) -> dict:
    """Sanitize the three diagram SVG payloads inside a flat proposal dict."""
    out = dict(sections)
    for key in _diagram_keys():
        if key in out and isinstance(out[key], str):
            out[key] = sanitize_svg(out[key])
    return out


def render_preview_html(
    render_model: ProposalRenderModel,
    *,
    include_diagrams: bool = True,
) -> str:
    """Render a full, standalone HTML page from a ProposalRenderModel.

    The output uses the SAME jinja2 template and CSS as the deliverable
    PDF, so the preview is a faithful representation of what the client
    will receive. SVG diagrams are sanitized before insertion.
    """
    from app.config.settings import settings

    proposal = render_model.to_proposal_dict()
    proposal = normalize_proposal(proposal)
    proposal = _sanitize_diagrams(proposal)

    metadata = proposal.get("metadata", {})
    pricing_currency = (proposal.get("pricing") or {}).get("currency") if isinstance(proposal.get("pricing"), dict) else None
    if pricing_currency and not metadata.get("currency"):
        metadata = {**metadata, "currency": pricing_currency}

    # Build TOC entries
    from app.export.renderers.common import section_order_from_rules, SECTION_LABELS

    toc_keys = section_order_from_rules()
    toc_entries = [
        {"key": k, "label": SECTION_LABELS.get(k, k.replace("_", " ").title())}
        for k in toc_keys
        if k not in ("cover_page", "table_of_contents")
        and proposal.get(k) is not None
    ]

    css_path = TEMPLATE_DIR / "proposal.css"
    base_css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    branding_css = _build_branding_css(render_model.branding)
    page_css = _build_page_css(render_model.page_size, render_model.margins_mm)
    header_footer_css = _build_header_footer_css(
        render_model.header.model_dump(), render_model.footer.model_dump()
    )
    cover_css = _build_cover_css(render_model.cover.accent_style)
    theme_css = _build_theme_css(render_model.theme)
    css = "\n".join([base_css, branding_css, page_css, header_footer_css, cover_css, theme_css])

    # Build section_order: content sections + diagrams if any SVG payloads exist
    section_order = [s.key for s in render_model.content_sections()]
    has_diagrams = any(proposal.get(k) for k in _diagram_keys())
    if has_diagrams and "diagrams" not in section_order:
        section_order.append("diagrams")

    context = {
        "css": css,
        "metadata": metadata,
        "watermark_uri": HTMLPDFRenderer._build_watermark_uri(str(metadata.get("company_name") or "")),
        "toc_entries": toc_entries,
        "section_order": section_order,
        "include_diagrams_appendix": include_diagrams and settings.ENABLE_DIAGRAMS_APPENDIX,
        "header_left": render_model.header.left or "",
        "header_center": render_model.header.center or "",
        "header_right": render_model.header.right or "CONFIDENTIAL",
        "cover_show_confidential": render_model.cover.show_confidential,
        **{k: v for k, v in proposal.items() if k not in ("metadata",)},
    }

    template = _ENV.get_template("proposal.html")
    return template.render(**context)


def render_to_proposal_dict(render_model: ProposalRenderModel) -> dict:
    """Flatten a render model to the dict shape existing renderers consume.

    SVG diagrams are sanitized. This is the common contract used by
    HTML, PDF, DOCX, and PPTX renderers after Phase 11.2.
    """
    proposal = render_model.to_proposal_dict()
    return _sanitize_diagrams(proposal)
