# Motionfy Portal — финальная передача проекта

**Статус:** production portal работает, документ предназначен для передачи новому специалисту.  
**Проверка:** 2026-10-14  
**Публичный адрес:** `https://portal.motionfy.app/`  
**Сервер:** `146.103.41.33`  
**Рабочая директория:** `/home/claudeg/portal`

> Этот документ не содержит пароли, API keys, Telegram tokens, service-account JSON или другие секреты. Секреты передаются отдельно, защищённым способом, и никогда не должны попадать в Git, ZIP, логи, HTML или Telegram.

---

## 1. Что передаётся

Motionfy Portal — production-система управления AI-шаблонами и генерациями для iOS-приложения:

- админская web-панель;
- backend REST API;
- showcase и каталог шаблонов;
- onboarding sets и trial generation;
- adset/Adjust mapping;
- image, video и dual generation flows;
- iOS catalog export;
- fake/cache generation для preloaded onboarding photos;
- GPU worker management через vast.ai/ComfyUI;
- Grok/xAI routing;
- отдельный Cardio/OpenRouter endpoint;
- Telegram-уведомления о генерациях;
- аналитический контур Adjust + GA4/BigQuery + MySQL + Metabase.

---

## 2. Архитектура

```text
iOS app
  │
  ├── public onboarding / ad-config / catalog API
  ├── upload photo + preset + flow
  └── polling generation job
          │
          ▼
nginx + HTTPS: portal.motionfy.app
  │
  ├── /              → portal :8899
  └── /cardio/       → Cardio :8898
          │
          ▼
Motionfy backend: Python/aiohttp/api.py
  │
  ├── JSON/JSONL storage
  ├── MySQL motionfy
  ├── showcase media
  ├── fake onboarding cache
  ├── Grok/xAI
  ├── vast.ai worker / ComfyUI
  ├── iOS ZIP export
  └── Telegram notifications

Analytics:
  Adjust → buying/adsets
  GA4 → BigQuery
  MySQL → server generations/costs/users
  Metabase → saved cards and dashboards
```

### Frontend

Основной фронт — статические HTML/JavaScript страницы, без отдельной Node/Vite/Webpack сборки:

- `index.html` — главная админка и редакторы;
- `buying.html` — adsets, Adjust periods, onboarding mapping;
- `catalog.html`, `catalog-img2img.html` — catalog UI;
- `generate.html`, `generate-img2img.html`, `easy.html` — generation UI;
- `onboarding-preview.html` — визуальный просмотр onboarding;
- `track.html` — аналитическая страница под web auth;
- `login.html` — login.

### Backend

- Python 3;
- `aiohttp`;
- основной файл `/home/claudeg/portal/api.py`;
- runtime порт `8899`;
- systemd unit `motionfy-portal.service`;
- auth через cookie session и Bearer token;
- данные каталога/onboarding хранятся в JSON;
- media хранятся в `showcase/`.

---

## 3. Infrastructure stack

### Operating system

- Linux VPS;
- systemd services/timers;
- пользователь процесса: `claudeg`;
- system logs: journald;
- portal log: `/var/log/motionfy-portal.log`.

### Web/network

- nginx reverse proxy;
- HTTP 80 / HTTPS 443;
- TLS certificate для `portal.motionfy.app`;
- внешний DNS/CDN/Cloudflare layer;
- nginx config: `/etc/nginx/sites-available/motionfy-portal`;
- `/` проксируется на `127.0.0.1:8899`;
- `/cardio/` проксируется на `127.0.0.1:8898`;
- upload size и proxy headers важны для image/video flows.

### Containers

Docker Engine установлен и запущен как systemd service. Production portal сейчас работает **не в Docker**, а напрямую через systemd и Python virtualenv.

Docker Compose plugin в текущем CLI не обнаружен. Наличие Docker не означает, что portal или Metabase можно переносить простым `docker compose up`: нужно отдельно определить volumes, env и способ запуска Metabase.

### Database

- MySQL Community Server;
- service: `mysql.service`;
- product database: `motionfy`;
- server-side generation/user/statistics data;
- отдельная Metabase application database хранит saved cards, dashboards и query definitions;
- MySQL credentials не включаются в handoff.

### Metabase

- отдельный analytics/BI слой;
- runtime обнаружен как Java process с `metabase.jar`;
- использует BigQuery service account для GA4 analytics;
- saved cards могут вызываться через `/home/claudeg/analytics/bq.py`;
- перед миграцией нужно сохранить Metabase application DB и определить фактический service/container/volume;
- не переносить Metabase secret/config в открытый ZIP.

### BigQuery и GA4

- Google Cloud project: `motionfy-6889c`;
- GA4 export dataset: `analytics_533104015`;
- таблицы: `events_*`;
- read-only service account используется BigQuery/Metabase;
- helper: `/home/claudeg/analytics/bq.py`;
- поддерживаются inline SQL, SQL file, JSON output, dry-run и запуск Metabase card;
- BigQuery отражает client behavior, а не полную server generation truth.

### Analytics

- Adjust Report Service — attribution, adsets, installs, sessions, revenue;
- GA4/BigQuery — events, funnel, engagement, purchases;
- MySQL — actual generation, cost, users, showcase, server-side records;
- Metabase — dashboards/saved queries;
- report pipelines:
  - `/home/claudeg/analytics/reports/report5` — buyer portraits;
  - `report6` — payer behavior;
  - `report7` — per-user deep dive;
- аналитика запускается своим `/home/claudeg/analytics/.venv`, не системным Python.

### AI/GPU

- xAI/Grok — production image/video routing;
- OpenRouter — только через самостоятельный Cardio service;
- vast.ai — GPU instance marketplace/worker lifecycle;
- ComfyUI — workflow execution на worker;
- image/video media доступны worker через публичный `/showcase/`;
- worker configuration и credentials не входят в handoff archive.

### Python environments

Есть отдельные окружения:

- `/home/claudeg/portal/.venv` — production portal;
- `/home/claudeg/analytics/.venv` — BigQuery/analytics/report scripts;
- `/home/claudeg/people_bot/.venv` — отдельный Telegram character bot.

Не устанавливать пакеты в системный Python и не смешивать portal/analytics dependencies без проверки.

---

## 4. Production services

```text
motionfy-portal.service — active/running
  WorkingDirectory=/home/claudeg/portal
  EnvironmentFile=/home/claudeg/portal/portal.env
  ExecStart=/home/claudeg/portal/.venv/bin/python /home/claudeg/portal/api.py
  Restart=always

Cardio service — local :8898
Portal API      — local :8899
nginx           — public :80/:443
mysql           — local database service
Metabase        — separate Java/BI runtime
```

Основной restart:

```bash
cd /home/claudeg/portal
./restart_portal.sh
```

Перед изменением `api.py`:

```bash
/home/claudeg/portal/.venv/bin/python -m py_compile /home/claudeg/portal/api.py
```

---

## 5. Основные source-of-truth файлы

| Файл | Назначение |
|---|---|
| `api.py` | основной backend/API/runtime |
| `index.html` | главный admin SPA |
| `showcase.json` | showcase items, prompts, source/result/video |
| `ios_catalog.json` | iOS tabs/sections/items/hidden flags |
| `onboarding_sets.json` | onboarding screens, visibility, funnel |
| `ad_targeting.json` | Adjust adset mapping |
| `fake_cache.json` | preloaded onboarding result cache |
| `categories*.json` | flow categories |
| `metrics.json` | metrics/dashboard data |
| `generation_stats.json` | generation/cost statistics |
| `raw_requests.jsonl` | raw client generation diagnostics |
| `onboarding_access.jsonl` | onboarding access log |
| `ad_config_log.jsonl` | ad-config access log |
| `photo_hashes.json` | onboarding preloaded photo hashes |

`showcase.json` на момент проверки содержит 255 записей.

---

## 6. Production contracts

### Onboarding/adset

```text
Adjust attribution
  → /api/ios/public/ad-config
  → onboarding_set_id
  → /api/ios/public/onboarding/sets/{id}
```

Правила:

- exact `adset_id` имеет приоритет;
- старый name compatibility допускается только как fallback;
- неизвестный/пустой/ошибочный/скрытый adset всегда → `default`;
- скрытые sets остаются в admin, но не выдаются публично;
- `/buying` отображает актуальные Adjust adsets за выбранный период.

### iOS catalog preview

```text
generated_image — canonical single preview
split_preview   — только fallback при отсутствии generated_image
source_image    — input/reference, не card preview
video_url       — video result
```

Before/after split может оставаться в admin/history, но не должен экспортироваться как обычная iOS card.

После изменения catalog:

1. пересобрать `showcase/ios_catalog_images.zip`;
2. пересобрать `public/ios_catalog_v2_latest.zip`;
3. проверить `catalog.json`;
4. проверить media files внутри ZIP;
5. убедиться, что split refs/media отсутствуют;
6. учитывать client-side iOS cache.

Последняя cross-version export проверка: 453 позиции, 0 bad mappings, 0 split refs, 0 split media files.

### Generation

- img2img: source photo → image model → generated image;
- video: source photo → Stage 1 img2img → Stage 2 image-to-video;
- dance templates используют 9:16;
- Stage 2 обязан получить image input/first frame;
- нельзя заменять identity пользователя;
- prompts разделены image/video;
- dual: image1 + image2 → reference/stitch flow → one result.

---

## 7. Cardio service

Cardio — независимый portable service, не импортирует portal `api.py`.

Файлы:

- `cardio_api.py`;
- `cardio_admin.html`;
- `CARDIO_API.md`;
- `cardio_requirements.txt`;
- `cardio.env.example`;
- `cardio.service.example`;
- `cardio_nginx.conf.example`.

Endpoints:

- `/cardio/health`;
- `/cardio/v1/ai/chat`;
- `/cardio/admin/logs`;
- `/cardio/` — admin/docs UI.

OpenRouter key хранится только в server environment. Body/images/keys не должны логироваться.

---

## 8. Архивы и ZIP-файлы

### Передача документации

`/home/claudeg/portal_handoff_20261014.zip`

Содержит:

- `PORTAL_HANDOFF.md`;
- `PORTAL_HANDOFF_DOC_INDEX.md`;
- `API_DOCS.md`;
- `IOS_CATALOG_EXPORT.md`;
- `CARDIO_API.md`;
- `CHANGELOG.md`.

Секреты и media в архив не включены.

### Portable Cardio

`/home/claudeg/cardio_endpoint_20260924-060142.zip`

Standalone переносимый Cardio endpoint. Секреты в архив не включены. Перед запуском на новом сервере создать собственный env и reverse proxy.

### Portal backup без media

`/home/claudeg/portal_backup_nomedia_20260924-063641.tar.gz`

Backup portal files без media. Перед использованием проверить соответствие текущему production состоянию.

### Backup служебных скриптов

`/home/claudeg/portal_scripts_backup_20260921-125422.tar.gz`

Архив служебных скриптов без media.

### Важное ограничение архивов

Архивы — это rollback/передача, а не автоматически актуальный deploy artifact. Перед восстановлением сравнить даты, `api.py`, `index.html`, JSON contracts и текущий `CHANGELOG.md`.

---

## 9. Legacy-документация

- `README.md` описывает ранний GPU portal и старые пути — не считать главным runtime-документом;
- `API_DOCS.md` полезен как reference, но отдельные старые примеры catalog export требуют сверки с `IOS_CATALOG_EXPORT.md`;
- `HOSTER_TICKET_20260828.md` — исторический сетевой инцидент;
- report5/6/7 README и Claude agents относятся к analytics, не к deploy portal;
- `.bak-*` файлы — rollback snapshots, не source of truth.

При конфликте приоритет:

```text
текущий api.py / live behavior
  > текущие JSON files
  > IOS_CATALOG_EXPORT.md / PORTAL_HANDOFF.md
  > CHANGELOG.md
  > старые README/API examples
```

---

## 10. Что новый специалист должен сделать первым

1. Получить отдельный персональный доступ к серверу.
2. Создать private Git repository без env/secrets/media.
3. Зафиксировать baseline текущих файлов и hashes.
4. Сохранить encrypted backup env, nginx, systemd, MySQL и Metabase application DB.
5. Проверить public health, admin login и auth boundaries.
6. Проверить onboarding fallback на unknown adset → `default`.
7. Проверить iOS ZIP invariant: generated preview, no split refs/media.
8. Проверить один img2img и один video flow без production-risk изменений.
9. Проверить Cardio health и server-side secret handling.
10. Разделить Telegram portal notifications и Hermes control access.
11. Только после smoke tests выдавать deploy/restart permissions.

---

## 11. Что нельзя делать без согласования

- менять iOS JSON contract;
- менять preview precedence;
- удалять hidden templates вместо флага `hidden`;
- выполнять `Sync from Showcase` без повторной проверки hidden IDs;
- переносить secrets в HTML/ZIP/log/Telegram;
- удалять showcase media или JSON backups;
- менять nginx/auth/public routes без smoke tests;
- массово менять prompts/flows без QA;
- считать старый README актуальным вместо проверки live runtime.
