import hashlib
import hmac
import os
from datetime import timedelta

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import clock
from .audit import Refusal
from .config import settings
from .db import get_db
from .models import User

_bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$")
        candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
        return hmac.compare_digest(candidate.hex(), digest)
    except ValueError:
        return False


def make_token(user: User) -> str:
    return jwt.encode({"sub": str(user.id), "exp": clock.now() + timedelta(minutes=settings.jwt_minutes)}, settings.jwt_secret, algorithm="HS256")


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)) -> User:
    """The token carries identity only. Roles and active status are read from the database on every request."""
    if creds is None:
        raise Refusal(401, "UNAUTHENTICATED", "Sign in required")
    try:
        claims = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=["HS256"])
        user = db.get(User, int(claims["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise Refusal(401, "UNAUTHENTICATED", "Session expired or invalid") from None
    if user is None or not user.active:
        raise Refusal(401, "UNAUTHENTICATED", "Session expired or invalid")
    return user
