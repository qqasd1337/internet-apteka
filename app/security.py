"""Хеширование паролей, JWT-токены и зависимости для проверки прав."""

import hashlib
import hmac
import os
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from .config import ALGORITHM, COOKIE_NAME, SECRET_KEY, TOKEN_MINUTES
from .database import get_db
from .models import Role, User


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    return hmac.compare_digest(
        _scrypt(password, bytes.fromhex(salt)), bytes.fromhex(digest)
    )


def create_token(user: User) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    return jwt.encode(
        {"sub": str(user.id), "exp": expires}, SECRET_KEY, algorithm=ALGORITHM
    )


def get_optional_user(
    request: Request, db: Session = Depends(get_db)
) -> User | None:
    """Токен берётся из заголовка Authorization, а в браузере - из cookie."""
    header = request.headers.get("Authorization", "")
    token = (
        header[7:]
        if header.startswith("Bearer ")
        else request.cookies.get(COOKIE_NAME)
    )
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.InvalidTokenError:
        return None
    return db.get(User, int(payload["sub"]))


def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Необходимо войти в систему"
        )
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != Role.admin.value:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Доступ только для администратора"
        )
    return user
