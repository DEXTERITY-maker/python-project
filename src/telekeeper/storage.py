"""Хранилище заметок пользователей на основе JSON-файла."""

from __future__ import annotations

import json
from pathlib import Path


class NotesStorage:
    """Простейшее хранилище заметок: {user_id: [note, ...]} в JSON-файле.

    Каждая заметка имеет номер (1-based), по которому её можно удалить.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict[str, list[str]]:
        if not self.path.exists():
            return {}
        with self.path.open(encoding="utf-8") as fh:
            return json.load(fh)

    def _save(self, data: dict[str, list[str]]) -> None:
        with self.path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)

    def add(self, user_id: int, text: str) -> int:
        """Добавляет заметку и возвращает её номер (1-based)."""
        data = self._load()
        notes = data.setdefault(str(user_id), [])
        notes.append(text.strip())
        self._save(data)
        return len(notes)

    def list(self, user_id: int) -> list[str]:
        """Возвращает все заметки пользователя в порядке добавления."""
        return self._load().get(str(user_id), [])

    def delete(self, user_id: int, index: int) -> bool:
        """Удаляет заметку по 1-based номеру. True, если заметка удалена."""
        data = self._load()
        notes = data.get(str(user_id), [])
        if not 1 <= index <= len(notes):
            return False
        del notes[index - 1]
        if not notes:
            data.pop(str(user_id), None)
        self._save(data)
        return True

    def clear(self, user_id: int) -> int:
        """Удаляет все заметки пользователя и возвращает их количество."""
        data = self._load()
        notes = data.pop(str(user_id), [])
        self._save(data)
        return len(notes)
