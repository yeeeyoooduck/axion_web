# AXION

Торговый дашборд для **BTC-USDT** (таймфрейм **1H**): сбор свечей с OKX, гибридные торговые сигналы, история предсказаний с PnL, лента новостей и демо-счёт.

---

## Содержание

- [Обзор](#обзор)
- [Возможности](#возможности)
- [Стек](#стек)
- [Требования](#требования)
- [Быстрый старт](#быстрый-старт)
- [Конфигурация](#конфигурация)
- [Разработка](#разработка)
- [API](#api)
- [Фоновые задачи](#фоновые-задачи)
- [Структура репозитория](#структура-репозитория)
- [Коммиты](#коммиты)

---

## Обзор

AXION — full-stack приложение для мониторинга и анализа сигналов по BTC-USDT:

1. **Сбор данных** — публичный API OKX, upsert свечей в PostgreSQL.
2. **Сигналы** — правила теханализа (EMA, RSI, MACD, старший ТФ 4H), фильтр качества, LSTM-прогноз и сентимент новостей.
3. **UI** — график, панель сигналов, история предсказаний, новости, демо-торговля с виртуальным балансом.
4. **Фон** — Celery worker + beat для пайплайна, синка новостей и переобучения моделей.

Пара инструмент / таймфрейм зафиксированы в конфиге бэкенда (`app/config.py`) и во фронте (`web/src/market.ts`): **BTC-USDT**, **1H**.

---

## Возможности

| Область | Описание |
|---------|----------|
| Свечи | Загрузка и хранение OHLCV с OKX, отдача в UI и расчёты |
| Сигналы | `LONG` / `SHORT` / `NO_SIGNAL` с текстовым `reason` |
| ML | LSTM-прогноз цены; классификатор сентимента по новостям |
| Новости | RSS (CoinTelegraph) или CryptoPanic; перевод и классификация |
| PnL | История предсказаний, агрегация win rate и compound % |
| Аккаунт | JWT-авторизация, демо-счёт, открытие/закрытие сделок |
| Наблюдаемость | `/health`, Prometheus `/metrics` |

---

## Стек

| Слой | Технологии |
|------|------------|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 (asyncpg), Alembic |
| Очереди | Celery 5, Redis 7 |
| ML | PyTorch, NumPy |
| БД | PostgreSQL 16 |
| Frontend | React 19, Vite 8, Tailwind CSS 4, Redux Toolkit, lightweight-charts |
| Инфра | Docker, docker compose |

---

## Требования

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (рекомендуемый способ)
- Для локальной разработки фронта: Node.js 20+, npm
- Для локального Python без Docker: Postgres 16, Redis 7

---

## Быстрый старт

```bash
git clone https://github.com/yeeeyoooduck/axion_web.git
cd axion
cp .env.example .env   # опционально: свои секреты для Postgres и JWT
docker compose up --build
```

| Ресурс | URL |
|--------|-----|
| UI | http://localhost:8080 |
| API | http://localhost:8000 |
| Swagger | http://localhost:8000/docs |
| Health | http://localhost:8000/health |
| Postgres | `localhost:5433` — см. `POSTGRES_*` в `.env.example` |

### Первый запуск

После старта подождите ~1 мин: `beat` запустит пайплайн, `worker` подтянет свечи и посчитает сигналы. Если график пуст — на дашборде кнопка **«Запустить сбор»** (`POST /tasks/collect`).

Файлы весов ML (`ml/weights.pt`, `ml/sentiment_weights.pt`) **не входят в репозиторий** — они создаются worker'ом при обучении. До первого обучения сигналы работают на правилах теханализа и новостях; LSTM подключается после появления весов (beat: переобучение раз в сутки, либо после накопления свечей через `axion.tick`).

Лента новостей заполняется задачей `axion.sync_news_sentiment` (по умолчанию каждые 15 мин).

Пересборка только фронта после правок в `web/src/`:

```bash
docker compose build web && docker compose up -d --force-recreate web
```

---

## Конфигурация

Скопируйте [`.env.example`](.env.example) в `.env` — docker compose подхватывает его для `api`, `worker`, `beat` и `postgres`. Без `.env` используются dev-дефолты из `docker-compose.yml`.

Pydantic Settings ([`app/config.py`](app/config.py)) переопределяет параметры сигналов и ML через env в **UPPER_SNAKE_CASE** (например, `OKX_INST_ID`, `EMA_FAST`).

### Переменные окружения (основные)

| Переменная | Dev-дефолт | Описание |
|------------|------------|----------|
| `POSTGRES_DB` / `USER` / `PASSWORD` | `axion` | Учётные данные Postgres |
| `DATABASE_URL` | собирается из `POSTGRES_*` | PostgreSQL (asyncpg) |
| `REDIS_URL` | `redis://redis:6379/0` | Redis |
| `CELERY_BROKER_URL` | = `REDIS_URL` | Брокер Celery |
| `CELERY_RESULT_BACKEND` | = `REDIS_URL` | Backend результатов Celery |
| `AUTH_SECRET` | `change-me-before-production` | Секрет JWT — **обязательно сменить перед деплоем** |
| `ENV` | `dev` | При `production` API не стартует с дефолтным `AUTH_SECRET` |
| `CORS_ORIGINS` | localhost:5173,3000,8080 | Origins фронта (через запятую) |
| `CRYPTOPANIC_API_KEY` | — | CryptoPanic вместо одного RSS |
| `PIPELINE_INTERVAL_SECONDS` | `60` | Интервал `axion.tick` в beat |

### Параметры сигналов и ML (фрагмент)

Полный список — в [`app/config.py`](app/config.py).

| Группа | Ключевые параметры |
|--------|-------------------|
| OKX | `OKX_INST_ID`, `OKX_BAR`, `OKX_LIMIT` |
| Теханализ | `EMA_FAST`, `EMA_SLOW`, `RSI_PERIOD`, `SIGNAL_HTF_BAR` (4H) |
| LSTM | `LSTM_WEIGHTS_PATH`, `ML_FILTER_SIGNALS`, `ML_MIN_CONFIDENCE` |
| Новости | `NEWS_RSS_URL`, `NEWS_SYNC_INTERVAL_SECONDS`, `SENTIMENT_FILTER_SIGNALS` |
| Качество | `SIGNAL_QUALITY_GATE_ENABLED`, `SIGNAL_MIN_QUALITY_SCORE` |
| Алгоритм | `SIGNAL_ALGO_VERSION` — текущая версия: `v7-balance` |

### Фронтенд

| Переменная | Где задаётся | Описание |
|------------|--------------|----------|
| `VITE_API_BASE_URL` | build-arg в `docker-compose.yml` | URL API в production-сборке (`http://localhost:8000`) |

Локальная разработка — см. [web/README.md](web/README.md) и [web/.env.example](web/.env.example).

> **Production:** задайте уникальные `POSTGRES_PASSWORD` и `AUTH_SECRET`, установите `ENV=production`. Dev-дефолты не предназначены для публичного доступа.

---

## Разработка

### Backend в Docker, фронт на хосте

```bash
docker compose up api worker beat postgres redis
cd web && npm install && npm run dev
```

- Vite: http://localhost:5173  
- Прокси `/api` → `http://localhost:8000` ([`web/vite.config.ts`](web/vite.config.ts))

Python-код смонтирован в контейнеры — достаточно перезапуска `api` / `worker` / `beat`. Фронт попадает в Docker-образ только при `docker compose build web` (см. [web/README.md](web/README.md)).

### Python без Docker

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS
pip install -r requirements.txt
```

Нужны Postgres и Redis с URL из `docker-compose.yml`. API:

```bash
uvicorn server.main:app --reload --port 8000
celery -A core.celery_app worker -l INFO
celery -A core.celery_app beat -l INFO
```

### Сборка фронта

```bash
cd web && npm run build    # артефакты в web/dist/
cd web && npm run lint
```

---

## API

Полная спецификация — Swagger http://localhost:8000/docs и [`server/main.py`](server/main.py).

### Публичные

| Метод | Путь | Описание |
|-------|------|----------|
| `GET` | `/health` | Статус сервиса |
| `GET` | `/public/signal-stats` | Агрегированная статистика сигналов (PnL, win rate) |
| `GET` | `/metrics` | Prometheus metrics |

### Авторизация

| Метод | Путь | Описание |
|-------|------|----------|
| `POST` | `/auth/register` | Регистрация |
| `POST` | `/auth/login` | Вход, JWT |
| `GET` | `/auth/me` | Текущий пользователь |

### Данные и сигналы (JWT)

| Метод | Путь | Описание |
|-------|------|----------|
| `GET` | `/candles/latest` | Последняя свеча |
| `GET` | `/candles/recent` | Свечи для графика |
| `GET` | `/signals/latest` | Текущий сигнал и индикаторы |
| `GET` | `/predictions/latest` | Последнее предсказание |
| `GET` | `/predictions/history` | История с PnL (пагинация) |
| `GET` | `/predictions/pnl-summary` | Сводка PnL |
| `GET` | `/predictions/previous` | Предыдущее предсказание |
| `GET` | `/news/feed` | Лента новостей |

### Демо-счёт (JWT)

| Метод | Путь | Описание |
|-------|------|----------|
| `GET` | `/account/summary` | Баланс и открытые позиции |
| `GET` | `/account/trades/history` | История сделок |
| `POST` | `/account/trades/open` | Открыть позицию |
| `POST` | `/account/trades/{id}/close` | Закрыть позицию |
| `POST` | `/account/auto-trading` | Авто-торговля по сигналам |

### Задачи (JWT)

| Метод | Путь | Описание |
|-------|------|----------|
| `POST` | `/tasks/collect` | Ручной сбор свечей и расчёт сигнала |
| `POST` | `/tasks/walk-forward-train` | Walk-forward обучение |
| `POST` | `/tasks/rebuild-predictions` | Пересборка истории предсказаний |

---

## Фоновые задачи

Расписание задаётся в [`core/celery_app.py`](core/celery_app.py).

| Задача | Расписание (default) | Описание |
|--------|----------------------|----------|
| `axion.tick` | каждые 60 с | Сбор свечей + гибридный сигнал |
| `axion.sync_news_sentiment` | каждые 900 с | Синк RSS/CryptoPanic, сентимент |
| `axion.train_lstm_from_db` | каждые 86400 с | Переобучение LSTM |
| `axion.train_sentiment_from_db` | каждые 86400 с | Переобучение классификатора |
| `axion.run_walk_forward_train` | выкл. | Walk-forward (вкл.: `WALK_FORWARD_BEAT_ENABLED=true`) |

Ручной запуск отдельных задач — через соответствующие `POST /tasks/*` эндпоинты.

---

## Структура репозитория

```
axion/
├── api/              Клиент OKX, парсинг RSS / CryptoPanic
├── app/              Настройки приложения (Pydantic Settings)
├── core/             Индикаторы, сигналы, Celery-задачи, пайплайн новостей
├── ml/               LSTM, классификатор сентимента, веса моделей
├── server/           FastAPI, модели БД, миграции, auth
├── web/              React SPA (см. web/README.md)
├── Dockerfile        Python-образ (api / worker / beat)
├── docker-compose.yml
└── requirements.txt
```

---

## Коммиты

Формат — [Conventional Commits](https://www.conventionalcommits.org/):

```
feat(web): add trade history filter
fix(core): skip duplicate prediction rows
docs: update API table in README
```

Типы: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`.
