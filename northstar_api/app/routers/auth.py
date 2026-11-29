from fastapi import APIRouter, Depends
from psycopg import Connection

from app import repository as repo
from app.db import get_db
from app.deps import get_current_user
from app.errors import ApiError
from app.models import LoginIn
from app.security import create_access_token, verify_password

router = APIRouter(prefix='/auth', tags=['auth'])


@router.post('/login', summary='Sign in, return a JWT')
def login(body: LoginIn, conn: Connection = Depends(get_db)):
    user = repo.get_user_by_email(conn, body.email.strip())
    if not user or not user['is_active'] or not verify_password(body.password, user['password_hash']):
        raise ApiError(401, 'INVALID_CREDENTIALS', 'Email or password is incorrect.')
    token, expires_in = create_access_token(user['id'])
    return {'access_token': token, 'token_type': 'bearer', 'expires_in': expires_in,
            'user': {'id': user['id'], 'full_name': user['full_name'], 'role': user['role']}}


@router.get('/me', summary='Current user and role')
def me(user: dict = Depends(get_current_user)):
    return {k: user[k] for k in ('id', 'email', 'full_name', 'role')}
