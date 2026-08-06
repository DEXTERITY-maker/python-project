"""Тесты хранилища заметок."""

import json
from pathlib import Path

from telekeeper.storage import NotesStorage


def test_add_and_list(tmp_path: Path) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    assert storage.add(42, "купить молоко") == 1
    assert storage.add(42, "позвонить маме") == 2
    assert storage.list(42) == ["купить молоко", "позвонить маме"]


def test_notes_are_per_user(tmp_path: Path) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    storage.add(1, "одна")
    storage.add(2, "две")
    assert storage.list(1) == ["одна"]
    assert storage.list(2) == ["две"]


def test_search_by_substring(tmp_path: Path) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    storage.add(42, "купить молоко")
    storage.add(42, "позвонить маме")
    storage.add(42, "молоко для кота")
    assert storage.search(42, "молоко") == [(1, "купить молоко"), (3, "молоко для кота")]
    assert storage.search(42, "хлеб") == []


def test_search_is_case_insensitive_and_per_user(tmp_path: Path) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    storage.add(1, "Мама мыла раму")
    storage.add(2, "папа мыл пол")
    assert storage.search(1, "мама") == [(1, "Мама мыла раму")]
    assert storage.search(1, "папа") == []
    assert storage.search(2, "папа") == [(1, "папа мыл пол")]


def test_search_empty_query_returns_nothing(tmp_path: Path) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    storage.add(42, "a")
    assert storage.search(42, "") == []
    assert storage.search(42, "   ") == []


def test_edit_by_number(tmp_path: Path) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    storage.add(42, "a")
    storage.add(42, "b")
    assert storage.edit(42, 2, "новое") is True
    assert storage.list(42) == ["a", "новое"]
    assert storage.edit(42, 5, "x") is False
    assert storage.list(42) == ["a", "новое"]


def test_edit_is_per_user(tmp_path: Path) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    storage.add(1, "одна")
    storage.add(2, "две")
    assert storage.edit(1, 1, "изменена") is True
    assert storage.list(1) == ["изменена"]
    assert storage.list(2) == ["две"]


def test_delete_by_number(tmp_path: Path) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    storage.add(42, "a")
    storage.add(42, "b")
    assert storage.delete(42, 1) is True
    assert storage.list(42) == ["b"]
    assert storage.delete(42, 5) is False


def test_clear(tmp_path: Path) -> None:
    storage = NotesStorage(tmp_path / "notes.db")
    storage.add(42, "a")
    storage.add(42, "b")
    assert storage.clear(42) == 2
    assert storage.list(42) == []


def test_corrupt_db_file_does_not_crash(tmp_path: Path) -> None:
    path = tmp_path / "notes.db"
    path.write_text("{битый json", encoding="utf-8")
    storage = NotesStorage(path)
    assert storage.list(42) == []
    assert storage.add(42, "новое") == 1
    assert storage.list(42) == ["новое"]
    # повреждённый файл сохранён для разбора, база пересоздана
    assert list(tmp_path.glob("notes.db.corrupt-*"))


def test_migrates_legacy_json(tmp_path: Path) -> None:
    legacy = tmp_path / "notes.json"
    legacy.write_text(
        json.dumps({"42": ["купить молоко", "позвонить маме"]}),
        encoding="utf-8",
    )
    storage = NotesStorage(tmp_path / "notes.db")
    assert storage.list(42) == ["купить молоко", "позвонить маме"]
    assert storage.edit(42, 2, "позвонить папе") is True
    assert storage.list(42) == ["купить молоко", "позвонить папе"]
    # JSON переименован в .bak, данные живут в SQLite и переживают перезапуск
    assert not legacy.exists()
    assert (tmp_path / "notes.json.bak").exists()
    restarted = NotesStorage(tmp_path / "notes.db")
    assert restarted.list(42) == ["купить молоко", "позвонить папе"]


def test_migrates_json_at_custom_path(tmp_path: Path) -> None:
    """STORAGE_FILE, указывающий прямо на старый JSON, тоже переносится."""
    legacy = tmp_path / "notes.json"
    legacy.write_text(json.dumps({"7": ["только одна"]}), encoding="utf-8")
    storage = NotesStorage(legacy)
    assert storage.list(7) == ["только одна"]
    assert storage.add(7, "вторая") == 2
    assert (tmp_path / "notes.json.bak").exists()
