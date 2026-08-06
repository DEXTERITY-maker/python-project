"""Обработчики команд бота-хранителя заметок."""

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from telekeeper.config import get_settings
from telekeeper.storage import NotesStorage

router = Router()

# Максимальная длина заметки: слишком длинные не влезут в ответ /notes
# без риска упереться в лимит Telegram (4096 символов на сообщение).
MAX_NOTE_LENGTH = 2000

# Хранилище инициализируется лениво: модуль можно импортировать без BOT_TOKEN
# (утилиты, тесты) — файл хранилища создаётся при первом обращении.
storage: NotesStorage | None = None


def _get_storage() -> NotesStorage:
    global storage
    if storage is None:
        storage = NotesStorage(get_settings().storage_file)
    return storage

HELP_TEXT = (
    "Я telekeeper — твой личный хранитель заметок в Telegram 📝\n\n"
    "Команды:\n"
    "/add <текст> — сохранить заметку\n"
    "/notes — показать все заметки\n"
    "/search <текст> — найти заметки по тексту\n"
    "/edit <номер> <текст> — изменить заметку\n"
    "/del <номер> — удалить заметку по номеру\n"
    "/clear — стереть все заметки\n"
    "/export — выгрузить все заметки файлом\n"
    "/stats — статистика по заметкам\n"
    "/help — эта справка\n\n"
    "Любое обычное сообщение тоже сохраняется как заметка."
)


@router.message(CommandStart())
async def on_start(message: Message) -> None:
    name = message.from_user.first_name or "друг"
    await message.answer(f"Привет, {name}! 👋\n\n{HELP_TEXT}")


@router.message(Command("help"))
async def on_help(message: Message) -> None:
    await message.answer(HELP_TEXT)


@router.message(Command("add"))
async def on_add(message: Message, command: CommandObject) -> None:
    text = (command.args or "").strip()
    if not text:
        await message.answer("Пустая заметка. Формат: /add <текст>")
        return
    if len(text) > MAX_NOTE_LENGTH:
        await message.answer(f"⚠️ Слишком длинная заметка — максимум {MAX_NOTE_LENGTH} символов.")
        return
    number = _get_storage().add(message.from_user.id, text)
    await message.answer(f"✅ Заметка №{number} сохранена.")


PAGE_LIMIT = 3800  # запас под лимит Telegram (4096 символов на сообщение)


class NotesPage(CallbackData, prefix="notes_page"):
    """Навигация по страницам /notes: page — 0-based номер страницы."""

    page: int


class NotesClose(CallbackData, prefix="notes_close"):
    """Закрытие сообщения со списком заметок."""


def _paginate(notes: list[str], limit: int = PAGE_LIMIT) -> list[tuple[int, int]]:
    """Делит заметки на страницы по символам; возвращает (start, end) срезы."""
    pages: list[tuple[int, int]] = []
    start = 0
    length = 0
    for index, note in enumerate(notes):
        line_len = len(f"{index + 1}. {note}") + 1
        if index > start and length + line_len > limit:
            pages.append((start, index))
            start = index
            length = 0
        length += line_len
    pages.append((start, len(notes)))
    return pages


def _notes_page_text(notes: list[str], start: int, end: int) -> str:
    lines = [f"{i}. {note}" for i, note in enumerate(notes[start:end], start=start + 1)]
    return "📋 Ваши заметки:\n\n" + "\n".join(lines)


def _notes_keyboard(page: int, total_pages: int) -> InlineKeyboardMarkup:
    row: list[InlineKeyboardButton] = []
    if page > 0:
        row.append(
            InlineKeyboardButton(text="◀️ Назад", callback_data=NotesPage(page=page - 1).pack())
        )
    row.append(InlineKeyboardButton(text=f"{page + 1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1:
        row.append(
            InlineKeyboardButton(text="Вперёд ▶️", callback_data=NotesPage(page=page + 1).pack())
        )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            row,
            [InlineKeyboardButton(text="✖️ Закрыть", callback_data=NotesClose().pack())],
        ]
    )


@router.message(Command("notes"))
async def on_notes(message: Message) -> None:
    notes = _get_storage().list(message.from_user.id)
    if not notes:
        await message.answer("Заметок пока нет. Добавьте первую: /add <текст>")
        return
    pages = _paginate(notes)
    await message.answer(
        _notes_page_text(notes, *pages[0]),
        reply_markup=_notes_keyboard(0, len(pages)),
    )


@router.callback_query(NotesPage.filter())
async def on_notes_page(callback: CallbackQuery, callback_data: NotesPage) -> None:
    notes = _get_storage().list(callback.from_user.id)
    if not notes:
        await callback.message.edit_text("Заметок пока нет. Добавьте первую: /add <текст>")
        await callback.answer()
        return
    pages = _paginate(notes)
    page = min(max(callback_data.page, 0), len(pages) - 1)
    await callback.message.edit_text(
        _notes_page_text(notes, *pages[page]),
        reply_markup=_notes_keyboard(page, len(pages)),
    )
    await callback.answer()


@router.callback_query(NotesClose.filter())
async def on_notes_close(callback: CallbackQuery) -> None:
    await callback.message.delete()
    await callback.answer()


@router.callback_query(F.data == "noop")
async def on_notes_noop(callback: CallbackQuery) -> None:
    """Кнопка-счётчик страниц: просто гасит спиннер Telegram."""
    await callback.answer()


@router.message(Command("search"))
async def on_search(message: Message, command: CommandObject) -> None:
    query = (command.args or "").strip()
    if not query:
        await message.answer("Формат: /search <текст> (что ищем в заметках)")
        return
    found = _get_storage().search(message.from_user.id, query)
    if not found:
        await message.answer(f"🔍 По запросу «{query}» ничего не найдено.")
        return
    lines = [f"{i}. {note}" for i, note in found]
    await message.answer("🔍 Найдено:\n\n" + "\n".join(lines))


@router.message(Command("edit"))
async def on_edit(message: Message, command: CommandObject) -> None:
    parts = (command.args or "").strip().split(maxsplit=1)
    if len(parts) != 2:
        await message.answer("Формат: /edit <номер> <новый текст> (номер из списка /notes)")
        return
    try:
        index = int(parts[0])
    except ValueError:
        await message.answer("Формат: /edit <номер> <новый текст> (номер из списка /notes)")
        return
    new_text = parts[1].strip()
    if not new_text:
        await message.answer("Формат: /edit <номер> <новый текст> (номер из списка /notes)")
        return
    if len(new_text) > MAX_NOTE_LENGTH:
        await message.answer(f"⚠️ Слишком длинная заметка — максимум {MAX_NOTE_LENGTH} символов.")
        return
    if _get_storage().edit(message.from_user.id, index, new_text):
        await message.answer(f"✏️ Заметка №{index} обновлена.")
    else:
        await message.answer("Такого номера нет. Проверьте список: /notes")


@router.message(Command("del"))
async def on_delete(message: Message, command: CommandObject) -> None:
    raw = (command.args or "").strip()
    try:
        index = int(raw)
    except ValueError:
        await message.answer("Формат: /del <номер> (номер из списка /notes)")
        return
    if _get_storage().delete(message.from_user.id, index):
        await message.answer(f"🗑 Заметка №{index} удалена.")
    else:
        await message.answer("Такого номера нет. Проверьте список: /notes")


@router.message(Command("clear"))
async def on_clear(message: Message) -> None:
    removed = _get_storage().clear(message.from_user.id)
    await message.answer(f"🧹 Удалено заметок: {removed}.")


@router.message(Command("export"))
async def on_export(message: Message) -> None:
    """Выгружает все заметки пользователя текстовым файлом."""
    notes = _get_storage().list(message.from_user.id)
    if not notes:
        await message.answer("Заметок пока нет. Добавьте первую: /add <текст>")
        return
    text = "Заметки telekeeper\n\n" + "\n".join(
        f"{i}. {note}" for i, note in enumerate(notes, start=1)
    )
    await message.answer_document(
        BufferedInputFile(text.encode("utf-8"), filename="telekeeper-notes.txt")
    )


@router.message(Command("stats"))
async def on_stats(message: Message) -> None:
    """Показывает статистику по заметкам пользователя."""
    notes = _get_storage().list(message.from_user.id)
    total_chars = sum(len(note) for note in notes)
    await message.answer(
        f"📊 Статистика:\nЗаметок: {len(notes)}\nСимволов всего: {total_chars}"
    )


# Любой непустой текст без команды сохраняется как заметка — только в личке.
# В группах catch-all не срабатывает, иначе каждая реплика участников
# превращалась бы в заметку.
SAVE_TEXT_FILTER = (
    F.text.strip()
    & ~F.text.startswith("/")
    & (F.chat.type == "private")
)


@router.message(SAVE_TEXT_FILTER)
async def on_any_text(message: Message) -> None:
    """Любой текст без команды сохраняется как заметка — только в личке."""
    if len(message.text) > MAX_NOTE_LENGTH:
        await message.answer(f"⚠️ Слишком длинная заметка — максимум {MAX_NOTE_LENGTH} символов.")
        return
    number = _get_storage().add(message.from_user.id, message.text)
    await message.answer(f"✅ Сохранил как заметку №{number}. Список: /notes")
