"""Хранилище заметок пользователей на основе JSON-файла."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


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
        try:
            with self.path.open(encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            logger.warning("Файл хранилища %s повреждён, начинаю с пустого состояния", self.path)
            return {}

    def _save(self, data: dict[str, list[str]]) -> None:
        """Атомарная запись: временный файл + переименование."""
        fd, tmp_path = tempfile.mkstemp(dir=self.path.parent, prefix=self.path.name, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.path)
        except BaseException:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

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

    def search(self, user_id: int, query: str) -> list[tuple[int, str]]:
        """Ищет заметки по подстроке без учёта регистра.

        Возвращает пары (номер, текст) в порядке добавления.
        """
        query_lower = query.strip().lower()
        if not query_lower:
            return []
        return [
            (i, note)
            for i, note in enumerate(self._load().get(str(user_id), []), start=1)
            if query_lower in note.lower()
        ]

    def edit(self, user_id: int, index: int, text: str) -> bool:
        """Заменяет заметку по 1-based номеру. True, если заметка найдена."""
        data = self._load()
        notes = data.get(str(user_id), [])
        if not 1 <= index <= len(notes):
            return False
        notes[index - 1] = text.strip()
        self._save(data)
        return True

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
