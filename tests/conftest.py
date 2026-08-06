"""Общие настройки pytest."""

import os
import tempfile

# Модуль handlers читает настройки на импорте (BOT_TOKEN обязателен),
# поэтому тестовое окружение задаём до импорта тестовых модулей.
os.environ.setdefault("BOT_TOKEN", "test-token")
os.environ.setdefault(
    "STORAGE_FILE",
    os.path.join(tempfile.gettempdir(), "telekeeper-pytest-notes.json"),
)
