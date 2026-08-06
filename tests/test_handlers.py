"""Тесты обработчиков команд."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.filters import CommandObject

from telekeeper.handlers import notes
from telekeeper.storage import NotesStorage


def make_message(text: str, user_id: int = 42) -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        from_user=SimpleNamespace(id=user_id),
        answer=AsyncMock(),
    )


def run(coro) -> None:
    asyncio.run(coro)


def test_add_uses_command_args(tmp_path, monkeypatch) -> None:
    """Аргументы берутся из CommandObject, а не из сырого текста сообщения."""
    storage = NotesStorage(tmp_path / "notes.json")
    monkeypatch.setattr(notes, "storage", storage)
    msg = make_message("/add@SomeBot купить молоко")
    run(notes.on_add(msg, CommandObject(command="add", args="купить молоко", mention="SomeBot")))
    assert storage.list(42) == ["купить молоко"]


def test_add_without_args_rejected(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.json")
    monkeypatch.setattr(notes, "storage", storage)
    msg = make_message("/add")
    run(notes.on_add(msg, CommandObject(command="add", args=None)))
    assert storage.list(42) == []
    msg.answer.assert_awaited_once()


def test_del_uses_command_args(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.json")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    storage.add(42, "b")
    msg = make_message("/del@SomeBot 1")
    run(notes.on_delete(msg, CommandObject(command="del", args="1", mention="SomeBot")))
    assert storage.list(42) == ["b"]


def test_del_with_invalid_number(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.json")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    msg = make_message("/del abc")
    run(notes.on_delete(msg, CommandObject(command="del", args="abc")))
    assert storage.list(42) == ["a"]
    msg.answer.assert_awaited_once()


def test_edit_uses_command_args(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.json")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "старый текст")
    msg = make_message("/edit@SomeBot 1 новый текст")
    run(notes.on_edit(msg, CommandObject(command="edit", args="1 новый текст", mention="SomeBot")))
    assert storage.list(42) == ["новый текст"]


def test_edit_without_text_rejected(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.json")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    msg = make_message("/edit 1")
    run(notes.on_edit(msg, CommandObject(command="edit", args="1")))
    assert storage.list(42) == ["a"]
    msg.answer.assert_awaited_once()


def test_edit_out_of_range(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.json")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    msg = make_message("/edit 9 замена")
    run(notes.on_edit(msg, CommandObject(command="edit", args="9 замена")))
    assert storage.list(42) == ["a"]
    msg.answer.assert_awaited_once()


def test_any_text_saves_ordinary_message(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.json")
    monkeypatch.setattr(notes, "storage", storage)
    msg = make_message("просто мысль")
    run(notes.on_any_text(msg))
    assert storage.list(42) == ["просто мысль"]


def test_save_filter_excludes_commands_and_whitespace() -> None:
    assert notes.SAVE_TEXT_FILTER.resolve(make_message("просто мысль"))
    assert not notes.SAVE_TEXT_FILTER.resolve(make_message("  "))
    assert not notes.SAVE_TEXT_FILTER.resolve(make_message("/foo bar"))
