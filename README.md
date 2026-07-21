# Telegram Leads Finder Bot

Telegram-бот на Python (aiogram 3), который ищет Instagram-аккаунты через Serper API и сохраняет найденные лиды в Supabase (Postgres). 
Готов к деплою на Railway.

## 🛠️ Стек
- **Python 3.10+**
- **aiogram (v3)** — библиотека для работы с Telegram Bot API
- **supabase-py (v2)** — асинхронный клиент для Supabase
- **httpx** — асинхронный клиент для запросов к Serper API
- **dotenv** — управление конфигурацией через переменные окружения

---

## ⚙️ Установка и локальный запуск

1. **Клонируйте проект или перейдите в его папку**:
   ```bash
   cd telegram-serper-leads-bot
   ```

2. **Создайте и активируйте виртуальное окружение**:
   ```bash
   python -m venv venv
   # На Windows (Cmd):
   venv\Scripts\activate
   # На Windows (PowerShell):
   .\venv\Scripts\activate
   # На Linux/macOS:
   source venv/bin/activate
   ```

3. **Установите зависимости**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Настройте переменные окружения**:
   Скопируйте файл `.env.example` в `.env` и укажите ваши ключи:
   ```bash
   cp .env.example .env
   ```
   Заполните в `.env`:
   - `BOT_TOKEN` — токен от `@BotFather`
   - `SERPER_API_KEY` — ключ от [Serper API](https://google.serper.dev/search)
   - `SUPABASE_URL` — URL вашего проекта Supabase
   - `SUPABASE_KEY` — API-ключ (anon/service key) Supabase

5. **Создайте таблицу в Supabase**:
   Откройте SQL Editor в Supabase и выполните запрос из файла [migration.sql](file:///C:/Users/acer/.gemini/antigravity/scratch/telegram-serper-leads-bot/migration.sql):
   ```sql
   create table if not exists leads (
       id serial primary key,
       username text,
       link text unique,
       query text,
       status text default 'new',
       created_at timestamp with time zone default now()
   );
   ```

6. **Запустите бота**:
   ```bash
   python bot.py
   ```

---

## 🤖 Функционал и команды бота

- `/start` или `/help` — показать приветствие и описание команд.
- `/find [запрос]` — запустить поиск аккаунтов. Бот отправляет запрос в Serper API по шаблону `site:instagram.com [запрос]`, парсит органическую выдачу, вытягивает username и ссылку, сохраняет в Supabase (защищено от дубликатов) и отправляет список обратно с их ID из базы.
- `/status [id] [статус]` — обновить статус лида. Допустимые статусы: `new`, `contacted`, `replied`, `purchased`.
- `/leads` — показать все лиды в статусе `new`.
- `/leads all` — показать все лиды из базы данных, сгруппированные по их текущему статусу.

---

## 🧪 Тестирование
Для запуска юнит-тестов (проверка парсинга username из ссылок/заголовков):
```bash
pytest test_bot.py
```

---

## 🚀 Деплой на Railway

В проекте подготовлены `requirements.txt` и `Procfile`, которые автоматически считываются платформой Railway для запуска бота.

### Инструкция по добавлению переменных окружения в Railway:

1. **Создайте проект на Railway**:
   - Войдите на [Railway.app](https://railway.app).
   - Нажмите **New Project** -> **Deploy from GitHub repo** (выберите ваш репозиторий с ботом) или создайте пустой проект для CLI-деплоя.

2. **Перейдите в настройки переменных окружения**:
   - В панели управления Railway нажмите на ваш сервис (проект бота).
   - Выберите вкладку **Variables** (Переменные) в верхнем меню.

3. **Добавьте переменные**:
   Нажмите на кнопку **New Variable** (или **Add Variable**) и поочередно вставьте пары Ключ-Значение:
   - **BOT_TOKEN**: `[Ваш Telegram Bot Token]`
   - **SERPER_API_KEY**: `[Ваш Serper API Key]`
   - **SUPABASE_URL**: `[Ваш Supabase URL]`
   - **SUPABASE_KEY**: `[Ваш Supabase Anon/Service Key]`

4. **Запустите деплой**:
   После добавления переменных Railway автоматически перезапустит деплой (Redeploy). Бот считает новые переменные из окружения и запустится в режиме реального времени. Вы сможете отслеживать логи во вкладке **Logs**.
