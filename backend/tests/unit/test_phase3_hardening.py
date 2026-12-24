from fastapi.testclient import TestClient

from app.main import app
from app.services.upload_service import _validate_magic_bytes


def test_health_endpoint_returns_ok():
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_upload_magic_bytes_validation():
    assert _validate_magic_bytes(b"%PDF-1.7\n...", ".pdf") is True
    assert _validate_magic_bytes(b"<html>fake</html>", ".pdf") is False
    assert _validate_magic_bytes(b"PK\x03\x04dummy", ".docx") is True
    assert _validate_magic_bytes(b"%PDF-1.7", ".docx") is False
    assert _validate_magic_bytes(b"Hello world", ".txt") is True
    assert _validate_magic_bytes(b"bad\x00binary", ".txt") is False
    assert _validate_magic_bytes(b"", ".md") is False
