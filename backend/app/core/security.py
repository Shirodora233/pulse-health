from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from jose import JWTError, jwt


class PasswordHasher:
    """Encapsulates salted PBKDF2-SHA256 password hashing without native wheel quirks."""

    ITERATIONS: int = 200_000

    def hash_password(self, plain_password: str) -> str:
        salt = secrets.token_hex(16)
        derived = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            salt.encode("utf-8"),
            self.ITERATIONS,
        ).hex()
        return f"pbkdf2_sha256${self.ITERATIONS}${salt}${derived}"

    def verify_password(self, plain_password: str, password_hash: str) -> bool:
        parts = password_hash.split("$")
        if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
            return False
        iterations = int(parts[1])
        salt = parts[2]
        expected = parts[3]
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations,
        ).hex()
        return hmac.compare_digest(actual, expected)


class JwtTokenService:
    """Issues and validates signed JWT access tokens."""

    ALGORITHM: str = "HS256"

    def __init__(self, secret_key: str, expire_minutes: int) -> None:
        self._secret_key = secret_key
        self._expire_minutes = expire_minutes

    def create_access_token(self, user_id: UUID, email: str, is_demo: bool = False) -> str:
        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(user_id),
            "email": email,
            "is_demo": is_demo,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=self._expire_minutes)).timestamp()),
        }
        return jwt.encode(payload, self._secret_key, algorithm=self.ALGORITHM)

    def decode_user_id(self, token: str) -> UUID:
        try:
            payload = jwt.decode(token, self._secret_key, algorithms=[self.ALGORITHM])
            subject = payload.get("sub")
            if not subject:
                raise ValueError("Missing token subject")
            return UUID(subject)
        except (JWTError, ValueError) as exc:
            raise ValueError("Invalid or expired authentication token") from exc
