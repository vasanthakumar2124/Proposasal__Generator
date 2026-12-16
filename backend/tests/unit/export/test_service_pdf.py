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
