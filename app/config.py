"""Настройки приложения. Значения можно переопределить переменными окружения."""

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATABASE_URL = os.getenv(
    "APTEKA_DATABASE_URL", f"sqlite:///{BASE_DIR.parent / 'apteka.db'}"
)

# Если ключ не задан, он создаётся при запуске: после перезапуска нужно войти заново.
SECRET_KEY = os.getenv("APTEKA_SECRET_KEY") or secrets.token_hex(32)
ALGORITHM = "HS256"
TOKEN_MINUTES = 60 * 12
COOKIE_NAME = "access_token"
# При размещении на HTTPS установить APTEKA_COOKIE_SECURE=1
COOKIE_SECURE = os.getenv("APTEKA_COOKIE_SECURE") == "1"

DELIVERY_PRICE = 1000  # тенге
FREE_DELIVERY_FROM = 15000  # тенге
