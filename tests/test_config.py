"""Тесты конфигурации."""

from telekeeper.config import get_settings


def test_log_level_defaults_to_info(monkeypatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "test-token")
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    assert get_settings().log_level == "INFO"


def test_log_level_from_env(monkeypatch) -> None:
    monkeypatch.setenv("BOT_TOKEN", "test-token")
    monkeypatch.setenv("LOG_LEVEL", "debug")
    assert get_settings().log_level == "DEBUG"
