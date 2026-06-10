# AXION Web

React SPA дашборда AXION: график BTC-USDT, сигналы, история, новости, демо-торговля.

Документация бэкенда и общий запуск — [../README.md](../README.md).

---

## Содержание

- [Стек](#стек)
- [Требования](#требования)
- [Разработка](#разработка)
- [Конфигурация](#конфигурация)
- [Production-сборка](#production-сборка)
- [Маршруты](#маршруты)
- [Структура `src/`](#структура-src)
- [Команды](#команды)

---

## Стек

| | |
|---|---|
| UI | React 19, React Router 7 |
| Сборка | Vite 8, TypeScript 6 |
| Стили | Tailwind CSS 4 |
| Состояние | Redux Toolkit |
| График | lightweight-charts 5 |
| HTTP | `fetch` → FastAPI ([`src/api.ts`](src/api.ts)) |

---

## Требования

- Node.js 20+ (в Docker-образе — Node 22)
- Запущенный бэкенд AXION (`api`, `worker`, `beat`, `postgres`, `redis`)

---

## Разработка

Из корня репозитория:

```bash
docker compose up api worker beat postgres redis
```

В каталоге `web/`:

```bash
npm install
npm run dev
```

| Ресурс | URL |
|--------|-----|
| Dev-сервер | http://localhost:5173 |
| API (через прокси) | http://localhost:5173/api → `localhost:8000` |

Запросы идут на `/api/*` — Vite проксирует их на `http://localhost:8000`, префикс `/api` снимается ([`vite.config.ts`](vite.config.ts)). Отдельный `.env` для dev не нужен.

### Данные для графика

Нужны свечи в Postgres. `worker` и `beat` собирают их с OKX по расписанию, либо на дашборде — **«Запустить сбор»**.

В UI зафиксированы **BTC-USDT** и **1H** ([`src/market.ts`](src/market.ts)) — параметры бэкенда должны совпадать.

Проверка (JWT после логина):

```http
GET /candles/recent?inst_id=BTC-USDT&bar=1H
```

---

## Конфигурация

| Переменная | Когда | Описание |
|------------|-------|----------|
| `VITE_API_BASE_URL` | build / явный dev | Базовый URL API. Без неё dev ходит на `/api` (прокси Vite) |

Пример — [`.env.example`](.env.example).

Если `VITE_API_BASE_URL` задан явно, браузер обращается к API напрямую — на бэкенде нужен `CORS_ORIGINS` с `http://localhost:5173`.

---

## Production-сборка

Из корня репозитория:

```bash
docker compose up --build
```

| Ресурс | URL |
|--------|-----|
| UI | http://localhost:8080 |

При сборке образа `web` в бандл попадает `VITE_API_BASE_URL` (default: `http://localhost:8000`, см. [`Dockerfile`](Dockerfile) и `docker-compose.yml`).

После правок в `src/`:

```bash
docker compose build web && docker compose up -d --force-recreate web
```

Другой хост или HTTPS:

```bash
docker compose build web --build-arg VITE_API_BASE_URL=https://api.example.com
docker compose up -d --force-recreate web
```

Добавьте origin фронта в `CORS_ORIGINS` на API.

---

## Маршруты

| Путь | Страница | Доступ |
|------|----------|--------|
| `/` | Лендинг | публичный |
| `/auth` | Вход / регистрация | только гость |
| `/dashboard` | Обзор, график, сигналы | JWT |
| `/dashboard/trade` | Демо-торговля | JWT |
| `/dashboard/history` | История сделок и сигналов | JWT |
| `/dashboard/news` | Лента новостей | JWT |
| `/dashboard/profile` | Профиль | JWT |
| `/dashboard/support` | Поддержка | JWT |
| `/dashboard/settings` | Настройки (заглушка) | JWT |

---

## Структура `src/`

```
web/src/
├── api.ts              HTTP-клиент FastAPI
├── market.ts           BTC-USDT, 1H, лимиты графика
├── App.tsx             маршрутизация
├── pages/              лендинг, дашборд, торговля, история, новости
├── layouts/            PublicLayout, DashboardLayout
├── components/         график, сигналы, калькулятор, новости
├── store/              Redux: user, demoAccount
├── hooks/              useAiNewsFeed
└── utils/              signalReason, plainText
```

---

## Команды

| Команда | Описание |
|---------|----------|
| `npm run dev` | Dev-сервер с HMR (порт 5173) |
| `npm run build` | TypeScript + production-сборка в `dist/` |
| `npm run preview` | Локальный просмотр `dist/` |
| `npm run lint` | ESLint |
