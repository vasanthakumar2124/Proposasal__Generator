"""T7.2 tests: executive PDF branding/watermark, currency formatting, and ROI sanity."""

from app.config.constants import detect_currency, format_currency
from app.export.normalize import normalize_proposal
from app.export.renderers.html_renderer import html_pdf_renderer
from app.export.service import export_service


class TestExecutiveLayoutCurrencyAndROI:
    def test_currency_detection_and_formatting(self):
        assert detect_currency("Build an ERP system in INR 15 Lakhs for client") == "INR"
        assert detect_currency("Supply & Install Live Traffic Monitor Rs. 97,50,000/- with EMD Rs. 97,500") == "INR"
        assert detect_currency("Live Traffic Monitoring Platform") == "INR"
        assert detect_currency("Enterprise SaaS platform", explicit="EUR") == "EUR"
        assert detect_currency("Standard US city portal") == "USD"
        assert format_currency(45000, "INR") == "\u20b945,000"
        assert format_currency(450000, "INR") == "\u20b94,50,000"
        assert format_currency(9750000, "INR") == "\u20b997,50,000"
        assert format_currency(1200, "USD", "/month") == "$1,200/month"

    def test_html_renderer_includes_watermark_cover_badge_and_inr_currency(self):
        norm = normalize_proposal({
            "title": "Smart Traffic Command",
            "client_name": "Metro Transit",
            "company_name": "Acme Digital",
            "sections": {
                "executive_summary": {"business_overview": "City-wide corridor monitoring."},
                "pricing": {
                    "currency": "INR",
                    "one_time_cost": 450000,
                    "monthly_cost": 25000,
                    "annual_cost": 750000,
                    "five_year_tco": 1950000,
                    "payment_options": [
                        {"type": "Monthly", "description": "\u20b925,000/month", "amount": 300000}
                    ],
                    "effort_breakdown": {
                        "Core": {"hours": 80, "hourly_rate": 1500, "cost": 120000}
                    },
                },
                "custom_development_charges": [{"name": "ANPR Camera Adapter", "cost": 50000}],
            },
        })
        html = html_pdf_renderer.render_html(norm)
        assert "Project Proposal" in html
        assert "watermark-layer" in html
        assert "data:image/svg+xml;base64," in html
        assert "\u20b94,50,000" in html
        assert "\u20b925,000/month" in html
        assert "\u20b950,000" in html
        assert "$450,000" not in html

    def test_non_pdf_exports_respect_proposal_currency(self, tmp_path):
        norm = normalize_proposal({
            "title": "Euro ERP Rollout",
            "sections": {
                "pricing": {
                    "currency": "EUR",
                    "one_time_cost": 30000,
                    "monthly_cost": 1500,
                }
            },
        })
        out = export_service.export(norm, "html", str(tmp_path / "euro.html"))
        content = open(out, encoding="utf-8").read()
        assert "\u20ac30,000" in content
        assert "\u20ac1,500/month" in content
