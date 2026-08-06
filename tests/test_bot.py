"""Тесты точки входа."""

import logging

from telekeeper import bot


def _capture_basic_config(monkeypatch) -> dict:
    captured = {}

    def fake_basic_config(**kwargs) -> None:
        captured.update(kwargs)

    monkeypatch.setattr(logging, "basicConfig", fake_basic_config)
    return captured


def test_configure_logging_maps_level(monkeypatch) -> None:
    captured = _capture_basic_config(monkeypatch)
    bot._configure_logging("debug")
    assert captured["level"] == logging.DEBUG


def test_configure_logging_falls_back_to_info(monkeypatch) -> None:
    captured = _capture_basic_config(monkeypatch)
    bot._configure_logging("неизвестный")
    assert captured["level"] == logging.INFO
