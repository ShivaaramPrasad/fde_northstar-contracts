"""Password hashing (stdlib PBKDF2) and JWT creation/verification."""
import base64
import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt

from app.config import settings

_ITERATIONS = 200_000


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, _ITERATIONS)
    return 'pbkdf2_sha256${}${}${}'.format(
        _ITERATIONS, base64.b64encode(salt).decode(), base64.b64encode(digest).decode())


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt_b64, digest_b64 = stored.split('$')
    except ValueError:
        return False
    if algo != 'pbkdf2_sha256':
        return False
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), base64.b64decode(salt_b64), int(iterations))
    return hmac.compare_digest(digest, base64.b64decode(digest_b64))


def create_access_token(user_id: int) -> tuple[str, int]:
    """Returns (token, expires_in_seconds). The token carries only the user id; role is read from the DB."""
    expires_in = settings.jwt_expires_minutes * 60
    now = datetime.now(timezone.utc)
    payload = {'sub': str(user_id), 'iat': now, 'exp': now + timedelta(seconds=expires_in)}
    return jwt.encode(payload, settings.jwt_secret, algorithm='HS256'), expires_in


def decode_access_token(token: str) -> int:
    """Returns the user id or raises jwt.PyJWTError."""
    payload = jwt.decode(token, settings.jwt_secret, algorithms=['HS256'])
    return int(payload['sub'])
