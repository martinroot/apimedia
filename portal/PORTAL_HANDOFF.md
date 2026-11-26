# Motionfy Portal — передача проекта

**Назначение:** рабочая карта проекта для нового специалиста. Документ собран по текущему серверу и действующим файлам, а не по старому README.

**Дата проверки:** 2026-10-14  
**Хост:** `146.103.41.33`  
**Публичный портал:** `https://portal.motionfy.app/`  
**Рабочая директория:** `/home/claudeg/portal`

> Секреты, токены, пароли и ключи намеренно не включены. Их нужно получать из защищённого server-side environment, а не из этого документа.

---

## 1. Общая модель проекта

### Портал
Motionfy Portal — административная web-система для управления каталогом AI-шаблонов, onboarding, trial generation, генерациями и экспортом каталога в iOS.

Основной процесс:

```text
iOS-приложение
  ├─ получает публичный onboarding/ad-config/catalog
  └─ отправляет фото + preset/flow на API
        ↓
Motionfy backend (aiohttp, api.py, :8899)
  ├─ валидирует preset и flow
  ├─ сохраняет job/медиа
  ├─ вызывает Grok/xAI или GPU worker
  ├─ пишет статистику и Telegram-уведомления
  └─ отдаёт JSON + media URLs
        ↓
GPU worker / ComfyUI на vast.ai
или xAI/Grok для production image/video
```

### Фронт
Основной фронт — серверная SPA без отдельной сборки:

- `/home/claudeg/portal/index.html` — главная админка;
- `buying.html` — adset/Adjust и onboarding mapping;
- `catalog.html`, `catalog-img2img.html` — каталоги;
- `generate.html`, `generate-img2img.html`, `easy.html` — генерация;
- `track.html` — аналитическая страница, закрытая web-auth;
- `onboarding-preview.html` — отдельный визуальный просмотр onboarding;
- `login.html` — авторизация.

Фронт обращается к backend через relative `/api/...`, поэтому работает за nginx без отдельного frontend-сервера. Основной UI — HTML + JavaScript + Bootstrap/dark UI.

### Бек
- Python 3 + `aiohttp`;
- основной файл: `/home/claudeg/portal/api.py`;
- альтернативный/старый API: `api_v2.py` — перед изменениями проверить, используется ли конкретный маршрут;
- порт: `127.0.0.1:8899` / service фактически слушает `0.0.0.0:8899`;
- systemd: `motionfy-portal.service`;
- запуск: `/home/claudeg/portal/.venv/bin/python /home/claudeg/portal/api.py`.

### Текущий агент
Серверные Telegram/AI-сценарии и аналитические рабочие инструкции ранее поддерживались Claude-агентами. Важные агентские документы находятся в:

- `/home/claudeg/.claude/agents/` — report5, report6, report7;
- `/home/claudeg/.claude/projects/-home-claudeg/memory/` — проектные правила Motionfy.

Это не production runtime. Это рабочая документация и контекст для аналитики/обслуживания. Секреты в новый handoff не переносить.

---

## 2. Стек и инфраструктура

### ОС и системный слой

- Linux 6.8 на VPS;
- `systemd` для постоянных сервисов и timers;
- пользователь запуска портала: `claudeg`;
- рабочая директория: `/home/claudeg/portal`;
- логи portal service: `/var/log/motionfy-portal.log`;
- systemd unit: `motionfy-portal.service`;
- MySQL Community Server как системный сервис `mysql.service`;
- Docker Engine установлен и запущен (`docker.service`), но текущий пользователь не имеет доступа к Docker socket; Docker Compose plugin в текущем CLI не обнаружен;
- не считать наличие Docker доказательством, что текущий portal runtime работает в контейнере: portal сейчас запускается напрямую через systemd + Python.

### Reverse proxy и сеть

- nginx — TLS termination, virtual host `portal.motionfy.app`;
- HTTP/HTTPS listeners: 80/443;
- `/` → `127.0.0.1:8899`;
- `/cardio/` → `127.0.0.1:8898`;
- сертификаты и proxy headers описаны в `/etc/nginx/sites-available/motionfy-portal`;
- публичный DNS/CDN/Cloudflare слой находится перед nginx и не должен изменяться без проверки DNS, TLS и origin reachability;
- `client_max_body_size` важен для upload/generation flows.

### Backend

- Python 3;
- `aiohttp` web server;
- основной runtime: `/home/claudeg/portal/.venv/bin/python`;
- монолитный backend: `api.py`;
- статические страницы и API обслуживаются одним процессом;
- JSON/JSONL — основной локальный storage для catalog, showcase, onboarding, logs и metrics;
- MySQL используется для части generation/user/statistics интеграций;
- auth: browser cookie session + Bearer token для API;
- media storage: `/home/claudeg/portal/showcase/`.

### Frontend

- plain HTML + vanilla JavaScript;
- Bootstrap/dark UI и CSS внутри страниц;
- отдельной Node/Vite/Webpack сборки нет;
- главный SPA: `index.html`;
- обновление фронта — изменение HTML/JS на диске; перед изменением проверять live response и browser cache;
- UI не должен менять iOS JSON contracts.

### Database и аналитическое хранилище

- MySQL Community Server локально на `127.0.0.1`;
- основная продуктовая база: `motionfy`;
- Metabase использует отдельную application database и сохраняет saved cards/queries;
- Metabase runtime обнаружен как Java-процесс с `metabase.jar`; не переносить credentials из скриптов или логов;
- Google BigQuery project: `motionfy-6889c`;
- GA4 export dataset/table pattern: `analytics_533104015.events_*`;
- read-only service account используется для аналитических запросов и Metabase;
- helper: `/home/claudeg/analytics/bq.py`, умеет inline SQL, SQL file, JSON output, dry-run и запуск saved Metabase card;
- аналитические venv и scripts находятся в `/home/claudeg/analytics/.venv` и `/home/claudeg/analytics/reports/`;
- BigQuery и MySQL не являются одним источником: GA4 даёт поведение, MySQL — серверные generation/cost/media данные; join требует временного окна и осторожной интерпретации.

### Контейнеры и Java

Docker допустим для изолированных сервисов/переноса, но production portal сейчас не контейнеризирован. Metabase работает отдельно от Python portal и должен документироваться как самостоятельный Java service/container. Перед миграцией определить его фактический способ запуска, volume с application DB и backup strategy.

### AI и GPU

- xAI/Grok — image/video production routing;
- OpenRouter — через независимый Cardio service;
- vast.ai — поиск/аренда GPU instance;
- ComfyUI — workflow execution на GPU worker;
- H200/B200/H100 priority и worker lifecycle описаны в актуальном changelog, но фактический offer/price всегда проверять через live API;
- media/result URLs должны быть доступны worker-у через публичный `/showcase/`.

### Data/observability/integrations

- Adjust Report Service — adset/install/session/revenue data;
- GA4/BigQuery — client events, funnel, purchase and engagement data;
- MySQL — server generation jobs, users, showcase and costs;
- Telegram — portal generation/status notifications и отдельный Hermes control channel; это разные контуры и их нельзя отключать/объединять без проверки;
- `raw_requests.jsonl`, `events.jsonl`, `onboarding_access.jsonl`, `ad_config_log.jsonl` — диагностические журналы, могут содержать IP, prompts и user-related data; доступ ограничить.

### Python packages/runtime check

Пакеты распределены по виртуальным окружениям. Portal venv и analytics venv различаются; не запускать analytics scripts системным Python. Минимальный набор по текущим файлам: `aiohttp`, Pillow, Google Cloud BigQuery client и project-specific integrations. Перед установкой пакетов сначала читать существующий environment/requirements, чтобы не менять production runtime.

Репозиторий Git в `/home/claudeg/portal` не обнаружен. Перед передачей нужно отдельно настроить private version control и backup без secrets/media.

---

## 3. Текущий runtime

### Systemd

```text
motionfy-portal.service — active/running
WorkingDirectory=/home/claudeg/portal
EnvironmentFile=/home/claudeg/portal/portal.env
ExecStart=/home/claudeg/portal/.venv/bin/python /home/claudeg/portal/api.py
Restart=always
RestartSec=5
```

Cardio слушает `127.0.0.1:8898` отдельным процессом/service-конфигурацией. Основной портал — `:8899`.

### Nginx

Для `portal.motionfy.app`:

- `/` → `127.0.0.1:8899`;
- `/cardio/` → `127.0.0.1:8898`;
- HTTPS certificate paths находятся в `/etc/nginx/sites-available/motionfy-portal`;
- конфигурация: `/etc/nginx/sites-available/motionfy-portal`.

### Безопасность

- админка требует login;
- публичными должны оставаться только явно предназначенные для iOS/media endpoints;
- API keys никогда не помещать в HTML, JSON catalog, git/zip, логи или Telegram;
- `/showcase/` публичен, потому что GPU worker скачивает оттуда входные media;
- перед изменением auth проверять, не ломается ли iOS public API и worker media download.

---

## 4. Основные данные и source of truth

| Область | Файл | Роль |
|---|---|---|
| backend | `api.py` | маршруты, auth, jobs, generation, export |
| админский UI | `index.html` | редактор каталога/onboarding |
| showcase | `showcase.json` | 255 карточек/шаблонов, source/result/video/prompts |
| iOS export | `ios_catalog.json` | tabs → sections → items, hidden flags |
| onboarding | `onboarding_sets.json` | screens, visibility, funnel/trial config |
| ad mapping | `ad_targeting.json` | Adjust adset → onboarding/boost section |
| fake onboarding | `fake_cache.json` | hash фото + preset → бесплатный preloaded trial result |
| categories | `categories*.json` | списки категорий по flow |
| metrics | `metrics.json`, `generation_stats.json` | статистика и стоимость |
| access logs | `raw_requests.jsonl`, `onboarding_access.jsonl`, `ad_config_log.jsonl` | диагностика; содержат чувствительные данные |

Текущие количественные проверки:

- `showcase.json`: 255 записей;
- типы showcase: `video`, `img2img`, `dual` и записи без type;
- `ios_catalog.json`: структура `tabs`, `main_gif_banners`;
- onboarding sets: читать фактический JSON — структура list, не dict;
- текущий iOS ZIP проверять через `catalog.json` и media contents, а не только через UI.

---

## 5. Generation flows

### Image / img2img
Фото пользователя → image model (сейчас production routing через Grok/xAI и/или сохранённый flow) → `generated_image`.

### Video
Фото пользователя → Stage 1 img2img для окружения/первого кадра → Stage 2 image-to-video → `video_url`.

Для dance-шаблонов важный контракт:

- не менять лицо/личность пользователя;
- Stage 2 обязан получить image input/first frame, а не только текст;
- prompts разделены на `image_prompt_positive` и `video_prompt_positive`;
- формат демо/пользовательского видео — 9:16;
- audio prompt должен явно задавать BPM, kick/snare/percussion, bass, build/drop и choreography.

### Dual
Два входных изображения → stitch/reference flow → один результат. Для dual нельзя путать `image1`, `image2`, `source_image` и catalog preview.

### Fake/preloaded onboarding generation
`fake_cache.json` связывает sha256 предварительно загруженного фото и preset с сохранённым результатом. Пользователь получает обычный job lifecycle, но GPU/Grok не вызывается и стоимость `0`. Изменения fake registry перечитываются по mtime; для проверки использовать `qa_fake.py` и `qa_onboarding.py`.

---

## 6. iOS contracts — критично

### Onboarding
Правильная цепочка:

```text
Adjust attribution/adset
 → /api/ios/public/ad-config
 → onboarding_set_id
 → /api/ios/public/onboarding/sets/{id}
```

- точный `adset_id` приоритетнее имени;
- неизвестный, пустой, скрытый или ошибочный adset всегда fallback на `default`;
- скрытые onboarding sets остаются в админке, но не выдаются публичному покупателю;
- `/buying` показывает актуальные Adjust adsets за выбранный период.

### Catalog preview
Каноническая карточка iOS должна получать одиночное generated preview:

```text
generated_image — основной preview
split_preview   — только fallback при полном отсутствии generated_image
source_image    — не card preview
video_url       — видео
```

Before/after split допустим для админской истории, но не как обычная карточка iOS. После любого изменения каталога:

1. удалить/rebuild `showcase/ios_catalog_images.zip`;
2. пересобрать `public/ios_catalog_v2_latest.zip`;
3. проверить `catalog.json` и media внутри ZIP;
4. проверить отсутствие split media/refs в публичном export;
5. учитывать кэш iOS-клиента.

Последняя зафиксированная cross-version проверка: 453 позиции, `bad_preview_mappings=0`, `split_preview_refs=0`, `split_media_files=0`.

---

## 7. Используемые внешние API

### xAI / Grok
Используется для image/video generation и части production routing. Ключ только server-side environment. Не переносить значение ключа в документы.

### vast.ai
Используется для поиска/аренды GPU worker и управления instance. Worker lifecycle: `starting → ready → busy → ready → stopping/destroyed`. На worker обычно ComfyUI API и media download через публичный portal `/showcase/`.

### ComfyUI
GPU worker pipeline, workflow JSON и setup scripts. Сохраняемые workflow/weights-описания нужно сверять с фактическим `templates.json` и worker image.

### Adjust
Источник adset attribution и buying data. Важный нюанс: dimension называется `adgroup`; ответ может быть `Name (id)`, backend умеет извлекать ID из скобок.

### GA4 / BigQuery
Аналитика install/session/revenue/events. События и валюты требуют аккуратной интерпретации: `value` может смешивать AUD/USD/GBP, не суммировать без currency conversion.

### OpenRouter/Cardio
Отдельный сервис:

- backend: `/home/claudeg/portal/cardio_api.py`;
- admin/docs: `cardio_admin.html`, `CARDIO_API.md`;
- local port `8898`;
- public prefix `https://portal.motionfy.app/cardio/`;
- OpenRouter key server-side;
- request bodies/images не логируются.

Cardio задуман переносимым и не должен получать импорты из `api.py`.

---

## 8. Операционные команды

```bash
# статус портала
systemctl status motionfy-portal.service --no-pager

# безопасная проверка Python
/home/claudeg/portal/.venv/bin/python -m py_compile /home/claudeg/portal/api.py

# перезапуск через проектный скрипт
cd /home/claudeg/portal
./restart_portal.sh

# health
curl -fsS https://portal.motionfy.app/api/health

# проверить live endpoint без вывода секретов
curl -I https://portal.motionfy.app/

# проверить iOS export
curl -fsS https://portal.motionfy.app/api/ios/public/catalog
```

Перед restart после изменения `api.py` сначала выполнить compile. Не перезапускать портал после каждого изменения статического HTML, если это не требуется cache/process behavior.

---

## 9. Что считать актуальным, а что legacy

### Актуально

- `api.py`, `index.html`, `showcase.json`, `ios_catalog.json`, `onboarding_sets.json`, `ad_targeting.json`;
- `IOS_CATALOG_EXPORT.md` — контракт iOS preview;
- `CARDIO_API.md` и Cardio files;
- последние записи `CHANGELOG.md` про onboarding, fake generation и iOS export;
- `PORTAL_HANDOFF.md` и связанные handoff docs.

### Актуально, но требует осторожности

- `api_v2.py`: альтернативный код, не считать главным без проверки маршрута;
- `fake_cache.json`: production onboarding behavior;
- `raw_requests.jsonl`: диагностический лог с персональными/промптными данными;
- `.bak-*`: только rollback, не source of truth;
- `hidden_templates.json` может находиться вне portal и является canonical списком hidden IDs, если он используется текущим процессом.

### Legacy / не использовать как описание текущей системы без сверки

- старый `README.md` описывает ранний GPU-template portal, default credentials и старую структуру `/var/www/html/gpu-portal`;
- старые разделы API docs всё ещё описывают split export как допустимый пример — это противоречит текущему iOS preview contract;
- `HOSTER_TICKET_20260828.md` — историческая сетевой инцидент, не runbook;
- аналитические README №5/6/7 — актуальны для аналитических отчётов, но не описывают web portal runtime.

---

## 10. Риски и открытые вопросы для нового специалиста

1. Нет Git-репозитория в `/home/claudeg/portal`: немедленно создать private repo/backup с исключением секретов и больших media.
2. `api.py` большой монолит; перед рефакторингом зафиксировать public JSON contracts и сделать regression tests.
3. `split_preview` всё ещё нужен админке/истории, но никогда не должен получить приоритет в iOS export.
4. Проверить фактический client-side adset flow на устройстве: iOS должен вызвать `ad-config`, а не напрямую всегда `default`.
5. Проверить production auth Cardio перед открытием сторонним приложениям.
6. Не менять `showcase.json` hidden flags для скрытия из iOS — hidden хранится в `ios_catalog.json`.
7. Не включать секреты в handoff ZIP, screenshots, logs или Telegram.
8. Отдельно документировать, какой Telegram bot отправляет portal notifications, а какой управляет Hermes; отключение Hermes group access не должно отключить portal notifications.
9. Сохранять backup перед массовым изменением catalog/onboarding/showcase.

---

## 11. Первый план передачи

1. Получить доступ к серверу через отдельный персональный аккаунт нового специалиста.
2. Выдать этот документ и read-only копию актуальных JSON/MD.
3. Настроить private Git и commit baseline без secrets/media.
4. Снять отдельный encrypted backup `portal.env`, `.cardio.env`, nginx/systemd configs.
5. Прогнать smoke tests: login, public onboarding, ad-config, public catalog, one test generation path, Cardio health.
6. Сверить iOS ZIP invariant: no split refs/media, hidden IDs absent, generated preview present.
7. Проверить Telegram routing и права отдельно от portal notifications.
8. Только после этого передавать deploy/restart permissions.
