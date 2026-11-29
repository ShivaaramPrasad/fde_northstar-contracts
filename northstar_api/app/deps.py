"""Auth dependency: verify the JWT, load the user from the DB, and check roles. Role is never read from the request."""
import uuid
from contextvars import ContextVar

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Connection

from app import repository as repo
from app.db import get_db
from app.errors import ApiError, forbidden
from app.security import decode_access_token

bearer = HTTPBearer(auto_error=False)

# Set per request by the middleware in main.py; written into every audit event.
correlation_id: ContextVar[str] = ContextVar('correlation_id', default='')


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                     conn: Connection = Depends(get_db)) -> dict:
    if creds is None:
        raise ApiError(401, 'NOT_AUTHENTICATED', 'Missing bearer token.')
    try:
        user_id = decode_access_token(creds.credentials)
    except jwt.ExpiredSignatureError:
        raise ApiError(401, 'TOKEN_EXPIRED', 'Token has expired. Sign in again.')
    except (jwt.PyJWTError, ValueError, KeyError):
        raise ApiError(401, 'INVALID_TOKEN', 'Token is invalid.')
    user = repo.get_user(conn, user_id)
    if not user or not user['is_active']:
        raise ApiError(401, 'INVALID_TOKEN', 'User is not active.')
    return user


def require_roles(*roles: str):
    def check(user: dict = Depends(get_current_user)) -> dict:
        if user['role'] not in roles:
            raise forbidden('ROLE_NOT_ALLOWED', f'This action needs one of these roles: {", ".join(roles)}.')
        return user
    return check
