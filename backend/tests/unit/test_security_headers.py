import asyncio
from unittest.mock import MagicMock


def _make_request(scheme="http"):
    req = MagicMock()
    req.url.scheme = scheme
    return req


def _make_response():
    resp = MagicMock()
    resp.headers = {}
    return resp


async def _call_next(request):
    return _make_response()


class TestSecurityHeaders:
    def test_headers_present(self):
        from app.middleware.security import SecurityHeadersMiddleware
        middleware = SecurityHeadersMiddleware(app=MagicMock())
        resp = asyncio.run(middleware.dispatch(_make_request(), _call_next))
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        assert resp.headers["X-Frame-Options"] == "DENY"
        assert resp.headers["X-XSS-Protection"] == "1; mode=block"
        assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
        assert "Permissions-Policy" in resp.headers

    def test_hsts_on_https(self):
        from app.middleware.security import SecurityHeadersMiddleware
        middleware = SecurityHeadersMiddleware(app=MagicMock())
        resp = asyncio.run(middleware.dispatch(_make_request("https"), _call_next))
        assert "Strict-Transport-Security" in resp.headers

    def test_no_hsts_on_http(self):
        from app.middleware.security import SecurityHeadersMiddleware
        middleware = SecurityHeadersMiddleware(app=MagicMock())
        resp = asyncio.run(middleware.dispatch(_make_request("http"), _call_next))
        assert "Strict-Transport-Security" not in resp.headers
