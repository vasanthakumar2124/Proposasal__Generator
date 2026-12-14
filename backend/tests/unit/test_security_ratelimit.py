import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

from app.middleware.rate_limit import _extract_user_id, _extract_org_id


class TestRateLimiterIdentity:
    def _make_request(self, authorization=None, client_host="127.0.0.1"):
        req = MagicMock()
        req.headers = {}
        if authorization:
            req.headers["authorization"] = authorization
        req.client = MagicMock()
        req.client.host = client_host
        return req

    @patch("app.middleware.rate_limit._extract_user_id")
    def test_unauthenticated_uses_client_ip(self, mock_extract):
        mock_extract.return_value = "127.0.0.1"
        req = self._make_request()
        result = _extract_user_id(req)
        assert result == "127.0.0.1"

    def test_jwt_sub_used_as_user_id(self):
        from jose import jwt
        from app.config.settings import settings
        token = jwt.encode(
            {"sub": "user123", "org_id": "org456", "exp": datetime.now(timezone.utc).timestamp() + 3600},
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM,
        )
        req = self._make_request(authorization=f"Bearer {token}")
        user_id = _extract_user_id(req)
        assert user_id == "user123"

    def test_jwt_org_id_used_for_org(self):
        from jose import jwt
        from app.config.settings import settings
        token = jwt.encode(
            {"sub": "user123", "org_id": "org456", "exp": datetime.now(timezone.utc).timestamp() + 3600},
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM,
        )
        req = self._make_request(authorization=f"Bearer {token}")
        org_id = _extract_org_id(req)
        assert org_id == "org456"

    def test_invalid_jwt_falls_back_to_client_ip(self):
        req = self._make_request(authorization="Bearer invalid_token")
        user_id = _extract_user_id(req)
        assert user_id == "127.0.0.1"

    def test_no_auth_falls_back_to_client_ip(self):
        req = self._make_request()
        user_id = _extract_user_id(req)
        assert user_id == "127.0.0.1"
