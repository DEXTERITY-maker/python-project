"""Хранилище заметок пользователей на основе SQLite."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS notes ("
    "user_id INTEGER NOT NULL, "
    "position INTEGER NOT NULL, "
    "text TEXT NOT NULL, "
    "PRIMARY KEY (user_id, position))"
)
_LEGACY_JSON = "notes.json"


class NotesStorage:
    """Хранилище заметок: таблица notes(user_id, position, text) в SQLite.

    Номер заметки (1-based) — это её позиция в списке пользователя;
    при удалении позиции последующих заметок сдвигаются вниз.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._migrated = False

    def _connect(self) -> sqlite3.Connection:
        self._migrate_legacy()
        try:
            conn = sqlite3.connect(self.path, isolation_level=None)
            conn.execute(_SCHEMA)
        except sqlite3.DatabaseError:
            logger.warning("Файл хранилища %s повреждён, пересоздаю (копия сохранена)", self.path)
            backup = self.path.with_name(
                f"{self.path.name}.corrupt-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
            )
            self.path.replace(backup)
            conn = sqlite3.connect(self.path, isolation_level=None)
            conn.execute(_SCHEMA)
        return conn

    @staticmethod
    def _is_json_file(path: Path) -> bool:
        """True, если файл начинается с '{' — похоже на legacy-JSON хранилище."""
        try:
            with path.open("rb") as fh:
                first = fh.read(1)
                while first and first in b" \t\r\n":
                    first = fh.read(1)
                return first == b"{"
        except OSError:
            return False

    def _migrate_legacy(self) -> None:
        """Переносит заметки из JSON-хранилища (версии <=0.0.7) в SQLite. Идемпотентно."""
        if self._migrated:
            return
        self._migrated = True
        if self._is_json_file(self.path):
            legacy = self.path
        elif self._is_json_file(self.path.parent / _LEGACY_JSON):
            legacy = self.path.parent / _LEGACY_JSON
        else:
            return
        try:
            with legacy.open(encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            logger.warning("Не удалось прочитать legacy-хранилище %s, пропускаю миграцию", legacy)
            return
        backup = legacy.with_suffix(".json.bak")
        if legacy == self.path:
            legacy.replace(backup)
        conn = sqlite3.connect(self.path, isolation_level=None)
        try:
            conn.execute(_SCHEMA)
            if conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]:
                return  # в базе уже есть данные — JSON не трогаем
            conn.execute("BEGIN")
            for user_id, notes in data.items():
                for pos, text in enumerate(notes, start=1):
                    conn.execute(
                        "INSERT INTO notes (user_id, position, text) VALUES (?, ?, ?)",
                        (int(user_id), pos, str(text)),
                    )
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()
        if legacy != self.path:
            legacy.replace(backup)
        logger.info("Заметки перенесены из %s в SQLite-хранилище %s", legacy, self.path)

    def add(self, user_id: int, text: str) -> int:
        """Добавляет заметку и возвращает её номер (1-based)."""
        conn = self._connect()
        try:
            pos = conn.execute(
                "SELECT COALESCE(MAX(position), 0) + 1 FROM notes WHERE user_id = ?", (user_id,)
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO notes (user_id, position, text) VALUES (?, ?, ?)",
                (user_id, pos, text.strip()),
            )
            return pos
        finally:
            conn.close()

    def list(self, user_id: int) -> list[str]:
        """Возвращает все заметки пользователя в порядке добавления."""
        conn = self._connect()
        try:
            return [
                row[0]
                for row in conn.execute(
                    "SELECT text FROM notes WHERE user_id = ? ORDER BY position", (user_id,)
                )
            ]
        finally:
            conn.close()

    def search(self, user_id: int, query: str) -> list[tuple[int, str]]:
        """Ищет заметки по подстроке без учёта регистра. Возвращает (номер, текст)."""
        query_lower = query.strip().lower()
        if not query_lower:
            return []
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT position, text FROM notes WHERE user_id = ? ORDER BY position", (user_id,)
            ).fetchall()
        finally:
            conn.close()
        return [(pos, text) for pos, text in rows if query_lower in text.lower()]

    def edit(self, user_id: int, index: int, text: str) -> bool:
        """Заменяет заметку по 1-based номеру. True, если заметка найдена."""
        conn = self._connect()
        try:
            cur = conn.execute(
                "UPDATE notes SET text = ? WHERE user_id = ? AND position = ?",
                (text.strip(), user_id, index),
            )
            return cur.rowcount > 0
        finally:
            conn.close()

    def delete(self, user_id: int, index: int) -> bool:
        """Удаляет заметку по 1-based номеру, сдвигая последующие вниз. True, если удалена."""
        conn = self._connect()
        try:
            conn.execute("BEGIN")
            try:
                cur = conn.execute(
                    "DELETE FROM notes WHERE user_id = ? AND position = ?", (user_id, index)
                )
                deleted = cur.rowcount > 0
                if deleted:
                    conn.execute(
                        "UPDATE notes SET position = position - 1 "
                        "WHERE user_id = ? AND position > ?",
                        (user_id, index),
                    )
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            return deleted
        finally:
            conn.close()

    def clear(self, user_id: int) -> int:
        """Удаляет все заметки пользователя и возвращает их количество."""
        conn = self._connect()
        try:
            return conn.execute("DELETE FROM notes WHERE user_id = ?", (user_id,)).rowcount
        finally:
            conn.close()
