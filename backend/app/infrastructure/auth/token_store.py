import hashlib
from datetime import datetime, timezone
from typing import Optional

from app.infrastructure.database.mongodb import get_database


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class TokenStore:
    """Stores single-use password-reset and email-verification tokens (SHA-256 hashed)."""

    async def store(
        self,
        user_id: str,
        token: str,
        token_type: str,
        expires_at: datetime,
    ) -> None:
        db = await get_database()
        await db.auth_tokens.insert_one(
            {
                "token_hash": hash_token(token),
                "user_id": user_id,
                "token_type": token_type,
                "expires_at": expires_at,
                "used": False,
                "created_at": datetime.now(timezone.utc),
            }
        )

    async def verify_and_consume(self, token: str, token_type: str) -> Optional[str]:
        db = await get_database()
        now = datetime.now(timezone.utc)
        doc = await db.auth_tokens.find_one_and_update(
            {
                "token_hash": hash_token(token),
                "token_type": token_type,
                "used": False,
                "expires_at": {"$gt": now},
            },
            {"$set": {"used": True, "used_at": now}},
        )
        if not doc:
            return None
        return str(doc["user_id"])


token_store = TokenStore()
