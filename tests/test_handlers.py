"""Тесты обработчиков команд."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.filters import CommandObject

from telekeeper.handlers import notes
from telekeeper.storage import NotesStorage


def make_message(text: str, user_id: int = 42, chat_type: str = "private") -> SimpleNamespace:
    return SimpleNamespace(
        text=text,
        from_user=SimpleNamespace(id=user_id),
        chat=SimpleNamespace(type=chat_type),
        answer=AsyncMock(),
        answer_document=AsyncMock(),
    )


def run(coro) -> None:
    asyncio.run(coro)


def test_add_uses_command_args(tmp_path, monkeypatch) -> None:
    """Аргументы берутся из CommandObject, а не из сырого текста сообщения."""
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    msg = make_message("/add@SomeBot купить молоко")
    run(notes.on_add(msg, CommandObject(command="add", args="купить молоко", mention="SomeBot")))
    assert storage.list(42) == ["купить молоко"]


def test_add_without_args_rejected(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    msg = make_message("/add")
    run(notes.on_add(msg, CommandObject(command="add", args=None)))
    assert storage.list(42) == []
    msg.answer.assert_awaited_once()


def test_del_uses_command_args(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    storage.add(42, "b")
    msg = make_message("/del@SomeBot 1")
    run(notes.on_delete(msg, CommandObject(command="del", args="1", mention="SomeBot")))
    assert storage.list(42) == ["b"]


def test_del_with_invalid_number(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    msg = make_message("/del abc")
    run(notes.on_delete(msg, CommandObject(command="del", args="abc")))
    assert storage.list(42) == ["a"]
    msg.answer.assert_awaited_once()


def test_search_uses_command_args(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "купить молоко")
    storage.add(42, "позвонить маме")
    msg = make_message("/search@SomeBot молоко")
    run(notes.on_search(msg, CommandObject(command="search", args="молоко", mention="SomeBot")))
    msg.answer.assert_awaited_once_with("🔍 Найдено:\n\n1. купить молоко")


def test_search_empty_query_rejected(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    msg = make_message("/search")
    run(notes.on_search(msg, CommandObject(command="search", args=None)))
    msg.answer.assert_awaited_once()


def test_search_no_matches(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "купить молоко")
    msg = make_message("/search хлеб")
    run(notes.on_search(msg, CommandObject(command="search", args="хлеб")))
    msg.answer.assert_awaited_once_with("🔍 По запросу «хлеб» ничего не найдено.")


def test_edit_uses_command_args(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "старый текст")
    msg = make_message("/edit@SomeBot 1 новый текст")
    run(notes.on_edit(msg, CommandObject(command="edit", args="1 новый текст", mention="SomeBot")))
    assert storage.list(42) == ["новый текст"]


def test_edit_without_text_rejected(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    msg = make_message("/edit 1")
    run(notes.on_edit(msg, CommandObject(command="edit", args="1")))
    assert storage.list(42) == ["a"]
    msg.answer.assert_awaited_once()


def test_edit_out_of_range(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    msg = make_message("/edit 9 замена")
    run(notes.on_edit(msg, CommandObject(command="edit", args="9 замена")))
    assert storage.list(42) == ["a"]
    msg.answer.assert_awaited_once()


def test_any_text_saves_ordinary_message(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    msg = make_message("просто мысль")
    run(notes.on_any_text(msg))
    assert storage.list(42) == ["просто мысль"]


def test_save_filter_private_plain_text_only() -> None:
    """Catch-all сохраняет только обычный текст в личке: без команд,
    пробелов и без сообщений из групп/каналов."""
    assert notes.SAVE_TEXT_FILTER.resolve(make_message("просто мысль"))
    assert not notes.SAVE_TEXT_FILTER.resolve(make_message("  "))
    assert not notes.SAVE_TEXT_FILTER.resolve(make_message("/foo bar"))
    assert not notes.SAVE_TEXT_FILTER.resolve(make_message("просто мысль", chat_type="group"))
    assert not notes.SAVE_TEXT_FILTER.resolve(make_message("просто мысль", chat_type="supergroup"))
    assert not notes.SAVE_TEXT_FILTER.resolve(make_message("просто мысль", chat_type="channel"))


def test_notes_long_list_split_into_chunks(tmp_path, monkeypatch) -> None:
    """Длинный список разбивается на несколько сообщений ≤4000 символов
    (лимит Telegram — 4096, иначе API вернёт 400)."""
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    for i in range(6):
        storage.add(42, f"заметка {i} " + "x" * 900)
    msg = make_message("/notes")
    run(notes.on_notes(msg))
    answers = [call.args[0] for call in msg.answer.await_args_list]
    assert len(answers) > 1
    assert answers[0].startswith("📋 Ваши заметки:\n\n")
    for text in answers:
        assert len(text) <= 4000


def test_add_too_long_rejected(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    msg = make_message("/add")
    run(notes.on_add(msg, CommandObject(command="add", args="x" * (notes.MAX_NOTE_LENGTH + 1))))
    assert storage.list(42) == []
    msg.answer.assert_awaited_once()


def test_any_text_too_long_rejected(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    msg = make_message("x" * (notes.MAX_NOTE_LENGTH + 1))
    run(notes.on_any_text(msg))
    assert storage.list(42) == []
    msg.answer.assert_awaited_once()


def test_edit_too_long_rejected(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "a")
    msg = make_message("/edit 1")
    run(notes.on_edit(msg, CommandObject(command="edit", args=f"1 {'x' * (notes.MAX_NOTE_LENGTH + 1)}")))
    assert storage.list(42) == ["a"]
    msg.answer.assert_awaited_once()


def test_export_sends_document(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "купить молоко")
    storage.add(42, "позвонить маме")
    msg = make_message("/export")
    run(notes.on_export(msg))
    msg.answer_document.assert_awaited_once()
    doc = msg.answer_document.await_args.args[0]
    assert doc.filename == "telekeeper-notes.txt"
    assert "1. купить молоко".encode() in doc.data
    assert "2. позвонить маме".encode() in doc.data


def test_export_empty_notes_rejected(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    msg = make_message("/export")
    run(notes.on_export(msg))
    msg.answer.assert_awaited_once()
    msg.answer_document.assert_not_awaited()


def test_stats_counts_notes(tmp_path, monkeypatch) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    monkeypatch.setattr(notes, "storage", storage)
    storage.add(42, "abc")
    storage.add(42, "de")
    msg = make_message("/stats")
    run(notes.on_stats(msg))
    msg.answer.assert_awaited_once_with("📊 Статистика:\nЗаметок: 2\nСимволов всего: 5")


def test_import_without_token_does_not_create_storage(monkeypatch) -> None:
    """Импорт notes.py без BOT_TOKEN не падает: storage создаётся лениво."""
    import importlib

    monkeypatch.delenv("BOT_TOKEN", raising=False)
    importlib.reload(notes)
    assert notes.storage is None
