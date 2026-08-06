# telekeeper 📝

Telegram-бот-хранитель заметок: сохраняйте мысли, списки и задачи прямо в чате.

## Возможности

- **Сохранение заметок** — командой `/add <текст>` или просто обычным сообщением
- **Список заметок** — `/notes`
- **Удаление** — `/del <номер>`
- **Очистка** — `/clear`
- Заметки хранятся отдельно для каждого пользователя

## Стек

- Python 3.10+
- [aiogram](https://docs.aiogram.dev/) 3.x — асинхронный фреймворк для Telegram Bot API
- `python-dotenv` — конфигурация через переменные окружения
- Хранилище: JSON-файл (`data/notes.json`), легко заменяется на SQLite/БД

## Быстрый старт

1. **Получите токен бота.** Напишите [@BotFather](https://t.me/BotFather) в Telegram,
   команда `/newbot` → имя и username бота → скопируйте токен вида `123456789:AA...`.

2. **Настройте окружение:**

   ```bash
   cp .env.example .env
   # впишите токен в .env: BOT_TOKEN=123456789:AA...
   ```

3. **Установите и запустите:**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -e ".[dev]"
   telekeeper
   ```

Бот запущен — напишите ему `/start` в Telegram.

## Структура проекта

```
src/telekeeper/
├── bot.py          # точка входа, поллинг
├── config.py       # настройки из окружения (.env)
├── storage.py      # JSON-хранилище заметок
└── handlers/
    └── notes.py    # команды бота
tests/              # тесты хранилища
```

## Тесты

```bash
pytest
```

## Лицензия

[Apache-2.0](LICENSE)
