from app.export.normalize import normalize_proposal

OBJECTID_PATTERN = r"^[0-9a-fA-F]{24}$"


class TestNormalizeMetadata:
    def test_metadata_constructed_from_db_fields(self):
        raw = {
            "title": "Bus Website",
            "organization_id": "org_abc",
            "created_at": "2026-07-30T10:00:00Z",
            "version": 1,
            "status": "draft",
        }
        result = normalize_proposal(raw)
        meta = result["metadata"]
        assert meta["proposal_title"] == "Bus Website"
        assert meta["company_name"] == ""
        assert meta["date"] == "2026-07-30"
        assert meta["version"] == "1"
        assert meta["status"] == "draft"

    def test_company_name_never_organization_id(self):
        raw = {
            "title": "Bus Website",
            "organization_id": "507f1f77bcf86cd799439011",
            "created_at": "2026-07-30T10:00:00Z",
        }
        result = normalize_proposal(raw)
        company_name = result["metadata"]["company_name"]
        assert not __import__("re").match(OBJECTID_PATTERN, company_name), (
            f"company_name leaked organization_id: {company_name!r}"
        )

    def test_company_logo_empty_when_not_configured(self):
        raw = {"title": "Bus Website"}
        result = normalize_proposal(raw)
        assert result["metadata"]["company_logo"] == ""

    def test_company_logo_uses_explicit_value(self, tmp_path, monkeypatch):
        from app.config.settings import settings

        monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
        logo_file = tmp_path / "custom.png"
        logo_file.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
        raw = {"title": "Bus Website", "company_logo": str(logo_file)}
        result = normalize_proposal(raw)
        assert result["metadata"]["company_logo"].startswith("data:image/png;base64,")

        data_uri = "data:image/png;base64,iVBORw0KGgo="
        raw_uri = {"title": "Bus Website", "company_logo": data_uri}
        assert normalize_proposal(raw_uri)["metadata"]["company_logo"] == data_uri

    def test_metadata_not_overwritten_when_already_present(self):
        raw = {
            "metadata": {
                "proposal_title": "Custom Title",
                "subtitle": "custom",
                "client_name": "Client",
                "company_name": "Company",
                "date": "2026-01-01",
                "version": "2.0",
                "status": "approved",
            },
            "title": "DB Title",
        }
        result = normalize_proposal(raw)
        meta = result["metadata"]
        assert meta["proposal_title"] == "Custom Title"
        assert meta["date"] == "2026-01-01"

    def test_metadata_uses_defaults_for_missing_fields(self):
        raw = {}
        result = normalize_proposal(raw)
        meta = result["metadata"]
        assert meta["proposal_title"] == "Proposal"
        assert meta["version"] == "1.0"

    def test_html_renderer_omits_cover_logo_when_empty_and_renders_when_present(self):
        from app.export.renderers.html_renderer import html_pdf_renderer

        no_logo_html = html_pdf_renderer.render_html(
            normalize_proposal({"title": "ABC Bid", "company_name": "abc"})
        )
        assert 'class="logo"' not in no_logo_html

        with_logo_html = html_pdf_renderer.render_html(
            normalize_proposal({
                "title": "ABC Bid",
                "company_name": "abc",
                "company_logo": "data:image/png;base64,iVBORw0KGgo=",
            })
        )
        assert 'class="logo"' in with_logo_html
        assert "data:image/png;base64,iVBORw0KGgo=" in with_logo_html
