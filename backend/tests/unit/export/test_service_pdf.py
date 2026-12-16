import pytest


class TestExportServicePDF:
    def test_pdf_renderer_is_html_pdf_renderer(self):
        from app.export.service import RENDERERS
        renderer = RENDERERS["pdf"]
        assert renderer.extension == ".pdf"
        assert hasattr(renderer, "_html_to_pdf") or hasattr(renderer, "render_html")

    def test_pdf_export_does_not_crash(self):
        try:
            from weasyprint import HTML  # noqa: F401
        except OSError:
            pytest.skip("WeasyPrint native dependencies not available")
        from app.export import export_service
        proposal = {
            "metadata": {"proposal_title": "TestPDF"},
            "executive_summary": {"business_overview": "test"},
        }
        path = export_service.export(proposal, "pdf")
        assert path.endswith(".pdf")
        import os
        assert os.path.getsize(path) > 0

    def test_reportlab_fallback_when_weasyprint_oserror(self, monkeypatch, tmp_path):
        from app.export.renderers.html_renderer import HTMLPDFRenderer

        renderer = HTMLPDFRenderer()

        def _missing_gtk(_html):
            raise OSError("cannot load library 'gobject-2.0-0'")

        monkeypatch.setattr(renderer, "_html_to_pdf", _missing_gtk)
        proposal = {
            "metadata": {"proposal_title": "Live Traffic Monitoring", "client_name": "City DOT"},
            "sections": {
                "executive_summary": {"business_overview": "Real-time traffic analytics platform."},
                "pricing": {"one_time_cost": 45000, "monthly_cost": 1200},
            },
        }
        out = renderer.render(proposal, str(tmp_path / "out.pdf"))
        with open(out, "rb") as f:
            header = f.read(5)
        assert header == b"%PDF-"

    def test_browser_pdf_fallback_used_before_reportlab(self, monkeypatch, tmp_path):
        from app.export.renderers.html_renderer import HTMLPDFRenderer

        renderer = HTMLPDFRenderer()

        def _missing_gtk(_html):
            raise OSError("cannot load library 'gobject-2.0-0'")

        monkeypatch.setattr(renderer, "_html_to_pdf", _missing_gtk)
        monkeypatch.setattr(renderer, "_browser_to_pdf", lambda _html: b"%PDF-1.4 headless-browser")

        proposal = {
            "metadata": {"proposal_title": "Browser PDF Check"},
            "executive_summary": {"business_overview": "Rendered via headless browser."},
        }
        out = renderer.render(proposal, str(tmp_path / "browser.pdf"))
        assert open(out, "rb").read() == b"%PDF-1.4 headless-browser"

    def test_reportlab_fallback_renders_svg_diagrams_tables_and_clean_text(self, monkeypatch, tmp_path):
        from pypdf import PdfReader
        from app.export.renderers.html_renderer import HTMLPDFRenderer

        renderer = HTMLPDFRenderer()
        monkeypatch.setattr(renderer, "_html_to_pdf", lambda _h: (_ for _ in ()).throw(OSError("no gtk")))
        monkeypatch.setattr(renderer, "_browser_to_pdf", lambda _h: None)

        arch_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 180">'
            '<rect x="20" y="20" width="160" height="50" rx="6" fill="#1a56db"/>'
            '<text x="100" y="50" font-size="12" fill="#ffffff" text-anchor="middle">Edge Sensor Gateway</text>'
            '<line x1="180" y1="45" x2="260" y2="45" stroke="#1a56db"/>'
            '<rect x="260" y="20" width="160" height="50" rx="6" fill="#059669"/>'
            '<text x="340" y="50" font-size="12" fill="#ffffff" text-anchor="middle">Traffic Stream API</text>'
            "</svg>"
        )
        proposal = {
            "metadata": {"proposal_title": "Real\u2011time Traffic Platform", "client_name": "City DOT"},
            "proposed_solution": {"overview": "End\u2011to\u2011end real\u2011time telemetry."},
            "pricing": {"one_time_cost": 45000, "monthly_cost": 1200},
            "architecture_diagram_svg": arch_svg,
        }
        out = renderer.render(proposal, str(tmp_path / "svg_fallback.pdf"))
        reader = PdfReader(out)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        assert "Real-time Traffic Platform" in text
        assert "Edge Sensor Gateway" in text
        assert "Traffic Stream API" in text
        assert "One-Time Development" in text
        assert "\u2011" not in text
        assert "\u25a0" not in text
