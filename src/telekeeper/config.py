"""Конфигурация бота: настройки берутся из переменных окружения и .env."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Настройки приложения."""

    bot_token: str
    storage_file: str = "data/notes.db"
    log_level: str = "INFO"


def get_settings() -> Settings:
    """Собирает настройки из окружения, падая с понятной ошибкой без токена."""
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "Переменная BOT_TOKEN не задана. "
            "Скопируйте .env.example в .env и вставьте токен от @BotFather."
        )
    return Settings(
        bot_token=token,
        storage_file=os.getenv("STORAGE_FILE", "data/notes.db"),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
