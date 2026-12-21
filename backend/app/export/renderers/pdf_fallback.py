"""Windows & fallback PDF rendering helpers (headless browser + SVG-aware ReportLab)."""

from __future__ import annotations

import io
import logging
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

from app.export.normalize import sanitize_export_text
from app.export.renderers.common import (
    SECTION_LABELS,
    build_section_blocks,
    section_order_from_rules,
)

logger = logging.getLogger("proposalcraft.export.pdf_fallback")

_BROWSER_BINARIES = (
    "google-chrome",
    "chromium",
    "chromium-browser",
    "msedge",
)

_WINDOWS_BROWSER_PATHS = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
)

_TTF_FONT_PAIRS = (
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
)


def _find_browser_executable() -> str | None:
    """Locate Chrome or Edge on the host machine without downloading anything."""
    for name in _BROWSER_BINARIES:
        resolved = shutil.which(name)
        if resolved:
            return resolved
    for candidate in _WINDOWS_BROWSER_PATHS:
        if os.path.isfile(candidate):
            return candidate
    return None


def _inject_chromium_print_shim(html: str) -> str:
    """Hide WeasyPrint running elements and add Chromium-native @page headers."""
    company_match = re.search(r'<meta\s+name="proposal-company"\s+content="([^"]*)"', html)
    company_label = (company_match.group(1) if company_match else "").replace('"', "").strip()
    top_left_rule = (
        f'@top-left {{ content: "{company_label}"; font-size: 8pt; color: #64748b; }}'
        if company_label
        else ""
    )
    shim = (
        "<style>"
        "@supports not (position: running(header_left)) {"
        ".running-header-left, .running-header-right { display: none !important; }"
        f"@page {{ {top_left_rule} @top-right {{ content: 'CONFIDENTIAL'; font-size: 8pt; color: #64748b; }}"
        " @bottom-left { content: 'Confidential \u2014 For Evaluation'; font-size: 8pt; color: #64748b; }"
        " @bottom-center { content: 'Page ' counter(page) ' of ' counter(pages); font-size: 8pt; color: #64748b; } }"
        "@page :first { @top-left { content: none; } @top-right { content: none; } @bottom-left { content: none; } @bottom-center { content: none; } }"
        "}"
        "@media print { body { -webkit-print-color-adjust: exact; print-color-adjust: exact; } }"
        "</style>"
    )
    if "</head>" in html:
        return html.replace("</head>", f"{shim}</head>", 1)
    return shim + html


def browser_html_to_pdf(html: str, timeout: int = 12) -> bytes | None:
    """Render full HTML/CSS/SVG to PDF bytes using headless Chrome/Edge if available."""
    exe = _find_browser_executable()
    if not exe:
        return None

    try:
        with tempfile.TemporaryDirectory(prefix="proposal_pdf_") as tmpdir:
            tmp_path = Path(tmpdir)
            html_path = tmp_path / "proposal.html"
            pdf_path = tmp_path / "proposal.pdf"
            profile_dir = tmp_path / "profile"
            profile_dir.mkdir(parents=True, exist_ok=True)
            html_path.write_text(_inject_chromium_print_shim(html), encoding="utf-8")

            proc = subprocess.run(
                [
                    exe,
                    "--headless=new",
                    "--disable-gpu",
                    "--no-pdf-header-footer",
                    f"--user-data-dir={profile_dir}",
                    f"--print-to-pdf={pdf_path}",
                    html_path.as_uri(),
                ],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            if proc.returncode == 0 and pdf_path.is_file():
                data = pdf_path.read_bytes()
                if data.startswith(b"%PDF-"):
                    return data
            logger.warning(
                "Headless browser PDF failed (rc=%s, exe=%s); falling back to ReportLab",
                proc.returncode,
                exe,
            )
    except Exception as exc:
        logger.warning("Headless browser PDF error (%s); falling back to ReportLab", exc)
    return None


def _register_unicode_fonts() -> tuple[str, str, bool]:
    """Register Unicode TTF fonts if present so symbols never turn into black boxes."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.pdfmetrics import registerFontFamily
    from reportlab.pdfbase.ttfonts import TTFont

    registered = set(pdfmetrics.getRegisteredFontNames())
    if "ProposalBody" in registered and "ProposalBold" in registered:
        return "ProposalBody", "ProposalBold", True

    for regular_path, bold_path in _TTF_FONT_PAIRS:
        if os.path.isfile(regular_path):
            try:
                pdfmetrics.registerFont(TTFont("ProposalBody", regular_path))
                bold_target = bold_path if os.path.isfile(bold_path) else regular_path
                pdfmetrics.registerFont(TTFont("ProposalBold", bold_target))
                registerFontFamily("ProposalBody", normal="ProposalBody", bold="ProposalBold")
                return "ProposalBody", "ProposalBold", True
            except Exception as exc:
                logger.debug("Could not register TTF font %s: %s", regular_path, exc)
    return "Helvetica", "Helvetica-Bold", False


def _parse_svg_color(raw: str | None, gradients: dict[str, str], default: str | None = None):
    from reportlab.lib import colors

    if not raw:
        return colors.HexColor(default) if default else None
    val = raw.strip()
    if val.lower() == "none":
        return None
    if val.startswith("url(#") and val.endswith(")"):
        grad_id = val[5:-1]
        val = gradients.get(grad_id, default or "#1a56db")
    if re.fullmatch(r"#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3}", val):
        try:
            return colors.HexColor(val)
        except Exception:
            return None
    return colors.HexColor(default) if default else None


def _svg_float(val: str | None, default: float = 0.0) -> float:
    if not val:
        return default
    try:
        return float(re.sub(r"[^\d.\-]", "", val) or default)
    except ValueError:
        return default


def _svg_to_drawing(svg_markup: str, max_width: float, font_name: str, ascii_safe: bool):
    """Convert inline SVG <rect>, <line>, and <text> elements into a ReportLab Drawing."""
    from reportlab.graphics.shapes import Drawing, Line, Rect, String

    if not svg_markup or "<svg" not in svg_markup:
        return None
    cleaned_xml = re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", svg_markup.strip())
    try:
        root = ET.fromstring(cleaned_xml)
    except ET.ParseError:
        return None

    view_box = (root.attrib.get("viewBox") or "").replace(",", " ").split()
    if len(view_box) == 4:
        vb_x, vb_y, vb_w, vb_h = (_svg_float(v) for v in view_box)
    else:
        vb_x, vb_y = 0.0, 0.0
        vb_w = _svg_float(root.attrib.get("width"), 800.0)
        vb_h = _svg_float(root.attrib.get("height"), 300.0)

    if vb_w <= 0 or vb_h <= 0:
        return None

    scale = min(max_width / vb_w, 1.0)
    drawing = Drawing(vb_w * scale, vb_h * scale)

    gradients: dict[str, str] = {}
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag == "linearGradient" and el.attrib.get("id"):
            for child in el:
                if child.tag.split("}")[-1] == "stop" and child.attrib.get("stop-color"):
                    gradients[el.attrib["id"]] = child.attrib["stop-color"]
                    break

    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag == "rect":
            x = (_svg_float(el.attrib.get("x")) - vb_x) * scale
            w = _svg_float(el.attrib.get("width")) * scale
            h = _svg_float(el.attrib.get("height")) * scale
            y_top = _svg_float(el.attrib.get("y")) - vb_y
            y = (vb_h - y_top - _svg_float(el.attrib.get("height"))) * scale
            rx = min(_svg_float(el.attrib.get("rx")) * scale, w / 2, h / 2)
            fill = _parse_svg_color(el.attrib.get("fill"), gradients)
            stroke = _parse_svg_color(el.attrib.get("stroke"), gradients)
            opacity = _svg_float(el.attrib.get("opacity"), 1.0)
            if fill is not None and opacity < 0.35:
                # Tint pale overlay boxes subtly instead of opaque solid blocks.
                fill = fill.clone(alpha=opacity)
            rect = Rect(
                x, y, w, h, rx=rx, ry=rx,
                fillColor=fill,
                strokeColor=stroke,
                strokeWidth=max(_svg_float(el.attrib.get("stroke-width"), 0.8 if stroke else 0.0) * scale, 0.4 if stroke else 0.0),
            )
            drawing.add(rect)
        elif tag == "line":
            x1 = (_svg_float(el.attrib.get("x1")) - vb_x) * scale
            y1 = (vb_h - (_svg_float(el.attrib.get("y1")) - vb_y)) * scale
            x2 = (_svg_float(el.attrib.get("x2")) - vb_x) * scale
            y2 = (vb_h - (_svg_float(el.attrib.get("y2")) - vb_y)) * scale
            stroke = _parse_svg_color(el.attrib.get("stroke"), gradients, "#1a56db")
            drawing.add(Line(x1, y1, x2, y2, strokeColor=stroke, strokeWidth=max(1.2 * scale, 0.75)))
        elif tag == "text":
            raw_text = "".join(el.itertext()).strip()
            if not raw_text:
                continue
            label = sanitize_export_text(raw_text, ascii_safe=ascii_safe)
            x = (_svg_float(el.attrib.get("x")) - vb_x) * scale
            y = (vb_h - (_svg_float(el.attrib.get("y")) - vb_y)) * scale
            font_size = max(_svg_float(el.attrib.get("font-size"), 10.0) * scale, 6.0)
            fill = _parse_svg_color(el.attrib.get("fill"), gradients, "#1e293b")
            anchor_map = {"middle": "middle", "end": "end"}
            anchor = anchor_map.get((el.attrib.get("text-anchor") or "").lower(), "start")
            drawing.add(
                String(
                    x, y, label,
                    fontName=font_name,
                    fontSize=font_size,
                    fillColor=fill,
                    textAnchor=anchor,
                )
            )

    return drawing if drawing.contents else None


def _build_styled_table(headers: list[str], rows: list[list], clean_fn, body_style, bold_font: str):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, Table, TableStyle

    header_style = ParagraphStyle(
        "TableHeaderCell",
        parent=body_style,
        fontName=bold_font,
        fontSize=9,
        leading=11,
        textColor=colors.white,
        spaceAfter=0,
    )
    cell_style = ParagraphStyle(
        "TableBodyCell",
        parent=body_style,
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#1f2937"),
        spaceAfter=0,
    )
    table_data = [[Paragraph(escape(clean_fn(h)), header_style) for h in headers]]
    for row in rows:
        table_data.append([Paragraph(escape(clean_fn(v)), cell_style) for v in row])

    col_count = max(len(headers), 1)
    avail_w = 495.0
    col_widths = [avail_w / col_count] * col_count
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a8a")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ])
    )
    return tbl


def render_reportlab_pdf(context: dict) -> bytes:
    """Pure-Python SVG- and Table-aware PDF fallback when WeasyPrint & Chrome are absent."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    body_font, bold_font, using_ttf = _register_unicode_fonts()

    def clean(val) -> str:
        return sanitize_export_text("" if val is None else str(val), ascii_safe=not using_ttf)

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
        fontName=bold_font,
        fontSize=22,
        leading=26,
        textColor=colors.HexColor("#1e3a8a"),
        spaceAfter=10,
    )
    subtitle_style = ParagraphStyle(
        "ProposalSubtitle",
        parent=styles["Normal"],
        fontName=body_font,
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#475569"),
        spaceAfter=18,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName=bold_font,
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#1d4ed8"),
        spaceBefore=14,
        spaceAfter=6,
    )
    subheading_style = ParagraphStyle(
        "SubHeading",
        parent=styles["Heading4"],
        fontName=bold_font,
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "BodyTextClean",
        parent=styles["Normal"],
        fontName=body_font,
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#1f2937"),
        spaceAfter=5,
    )
    caption_style = ParagraphStyle(
        "DiagramCaption",
        parent=body_style,
        fontSize=8.5,
        textColor=colors.HexColor("#64748b"),
        spaceBefore=4,
        spaceAfter=10,
    )

    story: list = []
    meta = context.get("metadata") or {}
    title = clean(meta.get("proposal_title") or "Project Proposal")
    client = clean(meta.get("prepared_for") or meta.get("client_name") or "").strip()
    company = clean(meta.get("prepared_by") or meta.get("company_name") or "").strip()

    story.append(Paragraph(escape(title), title_style))
    meta_parts = [p for p in (f"Prepared for {client}" if client else "", f"By {company}" if company else "") if p]
    if meta_parts:
        story.append(Paragraph(escape(" | ".join(meta_parts)), subtitle_style))

    def _embed_svg(svg_key: str, caption: str):
        svg_str = context.get(svg_key)
        if not svg_str or not context.get("include_diagrams_appendix", True):
            return
        drawing = _svg_to_drawing(svg_str, max_width=490.0, font_name=body_font, ascii_safe=not using_ttf)
        if drawing:
            story.append(Spacer(1, 6))
            story.append(drawing)
            story.append(Paragraph(escape(clean(caption)), caption_style))

    def _render_blocks(blocks: list[tuple]):
        for block in blocks:
            kind = block[0]
            if kind == "h3":
                story.append(Paragraph(escape(clean(block[1])), subheading_style))
            elif kind == "p":
                text = clean(block[1]).strip()
                if text and "<svg" not in text:
                    story.append(Paragraph(escape(text), body_style))
            elif kind == "bullets":
                for item in block[1]:
                    text = clean(item).strip()
                    if text and "<svg" not in text:
                        bullet_char = "•" if using_ttf else "*"
                        story.append(Paragraph(f"{bullet_char} {escape(text)}", body_style))
            elif kind == "table" and block[2]:
                story.append(_build_styled_table(block[1], block[2], clean, body_style, bold_font))
                story.append(Spacer(1, 8))

    seen: set[str] = set()
    currency = str(meta.get("currency") or "INR")
    order = context.get("section_order") or section_order_from_rules()
    for key in order:
        if key in ("cover_page", "table_of_contents", "diagrams") or key in seen:
            continue
        val = context.get(key)
        if not val:
            continue
        seen.add(key)
        label = SECTION_LABELS.get(key, key.replace("_", " ").title())
        story.append(Paragraph(escape(clean(label)), heading_style))
        _render_blocks(build_section_blocks(key, val, currency=currency, source=str(meta.get("source") or "")))
        if key == "proposed_solution":
            _embed_svg("architecture_diagram_svg", "System Architecture Overview")
            _embed_svg("workflow_diagram_svg", "Solution Workflow Overview")
        elif key == "timeline":
            _embed_svg("timeline_diagram_svg", "Delivery Timeline Overview")
        story.append(Spacer(1, 6))

    # Appendix SVGs when proposed_solution or timeline was omitted
    if context.get("include_diagrams_appendix", True):
        has_sol = bool(context.get("proposed_solution"))
        has_time = bool(context.get("timeline"))
        leftovers = []
        if not has_sol and context.get("architecture_diagram_svg"):
            leftovers.append(("architecture_diagram_svg", "System Architecture Overview"))
        if not has_sol and context.get("workflow_diagram_svg"):
            leftovers.append(("workflow_diagram_svg", "Solution Workflow Overview"))
        if not has_time and context.get("timeline_diagram_svg"):
            leftovers.append(("timeline_diagram_svg", "Delivery Timeline Overview"))
        if leftovers:
            story.append(Paragraph("Appendix A: Solution Architecture &amp; Workflow", heading_style))
            for svg_key, cap in leftovers:
                _embed_svg(svg_key, cap)

    if not story:
        story.append(Paragraph("Proposal Content", heading_style))

    doc.build(story)
    return buf.getvalue()
