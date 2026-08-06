"""Точка входа: запуск поллинга Telegram-бота."""

import asyncio
import logging

from aiogram import Bot, Dispatcher

from telekeeper.config import get_settings
from telekeeper.handlers.notes import router

_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def _configure_logging(level: str) -> None:
    """Настраивает корневой логгер; неизвестный уровень → INFO."""
    numeric = getattr(logging, level.upper(), None)
    if not isinstance(numeric, int):
        numeric = logging.INFO
    logging.basicConfig(level=numeric, format=_LOG_FORMAT, force=True)


async def run() -> None:
    """Подключает бота к Telegram и запускает приём сообщений."""
    settings = get_settings()
    _configure_logging(settings.log_level)
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()
    dp.include_router(router)
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


def main() -> None:
    """Консольная точка входа (команда `telekeeper`)."""
    asyncio.run(run())


if __name__ == "__main__":
    main()
