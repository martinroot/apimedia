# Motionfy — индекс старой Markdown-документации

## Что проверено

Проверены Markdown-файлы в `/home/claudeg/portal`, `/home/claudeg/analytics/reports/*` и рабочая документация Claude в `/home/claudeg/.claude/agents` + project memory.

## Portal docs

### 1. `PORTAL_HANDOFF.md` — НОВЫЙ, основной
Сводит архитектуру, frontend/backend, runtime, стек, API-интеграции, data source of truth, flows, iOS contracts, runbook и риски. Использовать как первый документ для передачи.

### 2. `API_DOCS.md` — частично актуальный
Полный исторический API reference. Полезен для поиска маршрутов и payloads. Нужна сверка с `api.py`: часть примеров и старых описаний уже не совпадает с текущим production export.

### 3. `README.md` — LEGACY
Описывает раннюю версию GPU portal: старый путь `/var/www/html/gpu-portal`, старую структуру templates/worker и default credentials. Не использовать как единственный источник текущего состояния.

### 4. `CHANGELOG.md` — актуальная история изменений
Самый полезный журнал изменений. Последние блоки про onboarding, fake generation, iOS export и worker являются рабочим контекстом. Старые блоки относятся к ранним версиям.

### 5. `IOS_CATALOG_EXPORT.md` — АКТУАЛЬНЫЙ контракт
Обязательный документ по iOS preview. `generated_image` — canonical; split/before-after запрещён как основной card preview. После export требуется проверка ZIP и cache.

### 6. `CARDIO_API.md` — АКТУАЛЬНЫЙ отдельный сервис
Описывает независимый OpenRouter bridge на `:8898`, HTTPS prefix `/cardio/`, модели, server-side key и отсутствие body/image logging.

### 7. `HOSTER_TICKET_20260828.md` — ИСТОРИЧЕСКИЙ инцидент
Сетевой тикет по packet loss/VPS. Нужен только если повторится проблема с первым hop/Cloudflare.

## Analytics docs

- `analytics/reports/report5/README.md` — запуск отчёта портретов покупателей;
- `analytics/reports/report6/README.md` — поведение всех платящих;
- `analytics/reports/report7/README.md` — deep dive по одному user.

Эти документы относятся к аналитическому контуру, не к portal deployment.

## Claude agent docs

### Активные аналитические агенты

- `~/.claude/agents/report5-buyer-portraits.md` — Отчёт №5;
- `~/.claude/agents/report6-payer-behaviour.md` — Отчёт №6;
- `~/.claude/agents/report7-user-deepdive.md` — Отчёт №7.

### Важные проектные memory-файлы

- `motionfy-ad-targeting.md` — Adjust adset → onboarding/boost section;
- `motionfy-hiding-templates.md` — hidden только в `ios_catalog.json`, не в `showcase.json`;
- `motionfy-token-pack-pricing.md` — цены и валютные caveats;
- остальные Motionfy memory-файлы перечислены в `~/.claude/projects/-home-claudeg/memory/MEMORY.md`.

## Документы, которым нельзя слепо доверять

- старые README/API examples до текущего iOS export fix;
- backup `.md`/копии, если появятся в архивных папках;
- тексты, где указан старый путь, старый порт, старый flow или split как допустимый card preview.

## Секреты

В этот индекс и handoff не включены значения:

- `portal.env`;
- `.cardio.env`;
- Hermes/Telegram `.env`;
- BigQuery service account;
- xAI/OpenRouter/Vast/Adjust credentials.
