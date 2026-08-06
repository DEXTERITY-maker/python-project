"""Обработчики команд бота-хранителя заметок."""

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message

from telekeeper.config import get_settings
from telekeeper.storage import NotesStorage

router = Router()
storage = NotesStorage(get_settings().storage_file)

HELP_TEXT = (
    "Я telekeeper — твой личный хранитель заметок в Telegram 📝\n\n"
    "Команды:\n"
    "/add <текст> — сохранить заметку\n"
    "/notes — показать все заметки\n"
    "/search <текст> — найти заметки по тексту\n"
    "/edit <номер> <текст> — изменить заметку\n"
    "/del <номер> — удалить заметку по номеру\n"
    "/clear — стереть все заметки\n"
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
    number = storage.add(message.from_user.id, text)
    await message.answer(f"✅ Заметка №{number} сохранена.")


@router.message(Command("notes"))
async def on_notes(message: Message) -> None:
    notes = storage.list(message.from_user.id)
    if not notes:
        await message.answer("Заметок пока нет. Добавьте первую: /add <текст>")
        return
    lines = [f"{i}. {note}" for i, note in enumerate(notes, start=1)]
    await message.answer("📋 Ваши заметки:\n\n" + "\n".join(lines))


@router.message(Command("search"))
async def on_search(message: Message, command: CommandObject) -> None:
    query = (command.args or "").strip()
    if not query:
        await message.answer("Формат: /search <текст> (что ищем в заметках)")
        return
    found = storage.search(message.from_user.id, query)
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
    if storage.edit(message.from_user.id, index, new_text):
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
    if storage.delete(message.from_user.id, index):
        await message.answer(f"🗑 Заметка №{index} удалена.")
    else:
        await message.answer("Такого номера нет. Проверьте список: /notes")


@router.message(Command("clear"))
async def on_clear(message: Message) -> None:
    removed = storage.clear(message.from_user.id)
    await message.answer(f"🧹 Удалено заметок: {removed}.")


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
    """Любой текст без команды сохраняется как заметка."""
    number = storage.add(message.from_user.id, message.text)
    await message.answer(f"✅ Сохранил как заметку №{number}. Список: /notes")
