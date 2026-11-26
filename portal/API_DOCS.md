# GPU Portal — API Documentation v2.7.0

**Base URL:** `http://YOUR_SERVER:8899`
**Auth:** Cookie (`gpu_session`) или `Authorization: Bearer <token>`

---

## Table of Contents

1. [Authentication](#1-authentication)
2. [Showcase (основной каталог)](#2-showcase)
3. [Dual Image (2-in-1)](#3-dual-image)
4. [iOS Catalog](#4-ios-catalog)
5. [iOS Public API (без авторизации)](#5-ios-public-api)
6. [Auto Creator (Grok AI)](#6-auto-creator)
7. [GPU Templates](#7-gpu-templates)
8. [Worker Management](#8-worker-management)
9. [Vast.ai Debug](#9-vastai-debug)
10. [Categories](#10-categories)
11. [Dashboard & Metrics](#11-dashboard)
12. [Workflows & Weights](#12-workflows)
13. [System](#13-system)

---

## 1. Authentication

Все endpoints кроме `/api/health`, `/api/login`, `/showcase/*` и `/api/ios/public/*` требуют авторизации.

### POST `/api/login`
Получить токен.

```bash
curl -X POST http://SERVER:8899/api/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "gpu2026"}'
```

**Response:**
```json
{
  "ok": true,
  "token": "0a7043628cd4b91b8a0e86bda3ec9d9775b69acf..."
}
```

**Использование токена** — два способа:

```bash
# Способ 1: Header
curl -H "Authorization: Bearer TOKEN" http://SERVER:8899/api/showcase

# Способ 2: Cookie (автоматически при логине через браузер)
curl -b "gpu_session=TOKEN" http://SERVER:8899/api/showcase
```

### POST `/api/logout`
Инвалидировать сессию.

---

## 2. Showcase (основной каталог)

Showcase — основное хранилище всех генераций (video, img2img, dual). Каждый item имеет:
- Исходное изображение (source_image)
- Сгенерированное изображение (generated_image)
- Видео (video_url) — для video-типа
- Split preview (split_preview) — склейка до/после
- 4 промпта (image pos/neg, video pos/neg)
- Категории, лайки, теги

### GET `/api/showcase`
Список с пагинацией и фильтрацией.

**Query params:**
| Param | Default | Description |
|-------|---------|-------------|
| `page` | 1 | Номер страницы |
| `per_page` | 40 | Элементов на странице |
| `type` | "" | Фильтр: `video`, `img2img`, `dual` |
| `tag` | "" | Фильтр по категории |
| `sort` | "likes" | Сортировка: `likes`, `newest` |

```bash
# Первые 10 video items, отсортированные по лайкам
curl "http://SERVER:8899/api/showcase?page=1&per_page=10&type=video&sort=likes" \
  -H "Authorization: Bearer TOKEN"
```

**Response:**
```json
{
  "items": [
    {
      "id": "sc-1774011702081",
      "name": "Fire Effect",
      "category": "video",
      "categories": ["video", "action"],
      "tags": [],
      "likes": 15,
      "source_image": "/showcase/sc_123.jpg",
      "split_preview": "/showcase/sc_123_split.jpg",
      "video_url": "/showcase/sc_123_output.mp4",
      "generated_image": "/showcase/sc_123_output.png",
      "description": "Person catches fire...",
      "created_at": 1774011702.081,
      "type": "video",
      "image1": null,
      "image2": null,
      "result_image": null
    }
  ],
  "total": 162,
  "page": 1,
  "per_page": 10,
  "pages": 17
}
```

> **Примечание:** Ответ возвращает "лёгкую" версию items — без тяжёлых полей (промпты, debug). Для полных данных используйте GET по ID.

### GET `/api/showcase/{id}`
Полные данные одного item.

```bash
curl http://SERVER:8899/api/showcase/sc-1774011702081 \
  -H "Authorization: Bearer TOKEN"
```

**Response:** полный объект со всеми полями включая промпты, параметры генерации, debug info.

### POST `/api/showcase`
Создать или обновить item. Если item с таким `id` существует — обновляется.

```bash
curl -X POST http://SERVER:8899/api/showcase \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "id": "my-item-1",
    "name": "Test Effect",
    "type": "video",
    "category": "action",
    "categories": ["action", "emotion"],
    "source_image": "/showcase/src.jpg",
    "video_url": "/showcase/output.mp4",
    "likes": 0
  }'
```

### DELETE `/api/showcase/{id}`
Удалить item + все его медиа-файлы с диска.

```bash
curl -X DELETE http://SERVER:8899/api/showcase/sc-1774011702081 \
  -H "Authorization: Bearer TOKEN"
```

### POST `/api/showcase/generate`
Запустить генерацию (video или img2img). Multipart form.

**Fields:**
| Field | Required | Description |
|-------|----------|-------------|
| `image` | Yes | Исходное фото (файл) |
| `template_id` | Yes | ID шаблона (`flux2-wan22-i2v`, `flux2-img2img`) |
| `image_prompt_positive` | No | Промпт для Flux 2 img2img |
| `image_prompt_negative` | No | Негативный промпт |
| `video_prompt_positive` | No | Промпт для Wan 2.2 видео |
| `video_prompt_negative` | No | Негативный промпт видео |
| `worker_url` | No | URL воркера (если пусто — auto boot) |
| `worker_auth` | No | Jupyter token воркера |

```bash
curl -X POST http://SERVER:8899/api/showcase/generate \
  -H "Authorization: Bearer TOKEN" \
  -F "template_id=flux2-wan22-i2v" \
  -F "image=@photo.jpg" \
  -F "image_prompt_positive=same person, evening gown, rooftop party" \
  -F "video_prompt_positive=slowly turns head, smiles at camera" \
  -F "worker_url=http://154.57.34.82:16274" \
  -F "worker_auth=jupyter_token_here"
```

**Response:**
```json
{"job_id": "sc-1774618600-67d485", "status": "queued"}
```

**Затем polling:**
```bash
curl http://SERVER:8899/api/jobs/sc-1774618600-67d485 \
  -H "Authorization: Bearer TOKEN"
```

**Статусы job:** `queued` → `starting_worker` → `waiting_health` → `generating` → `done` / `error`

**Что происходит при генерации:**
1. Изображение автоматически кропается до 9:16 (496×882)
2. Загружается на сервер, доступно по публичному URL
3. Если `worker_url` не указан — ищет/арендует GPU на vast.ai
4. Health check polling до 15 минут (worker может загружать модели)
5. Промпты инжектятся в ComfyUI workflow (Flux 2 + Wan 2.2 ноды)
6. Seed рандомизируется
7. Результат скачивается с ComfyUI и сохраняется в `/showcase/`
8. Split preview создаётся автоматически

### POST `/api/showcase/{id}/replace-image`
Заменить исходное изображение. Для dual items можно указать `field`.

```bash
# Заменить source_image
curl -X POST http://SERVER:8899/api/showcase/sc-123/replace-image \
  -H "Authorization: Bearer TOKEN" \
  -F "image=@new_photo.jpg"

# Заменить image1 (для dual items)
curl -X POST http://SERVER:8899/api/showcase/dual-123/replace-image \
  -H "Authorization: Bearer TOKEN" \
  -F "image=@new_photo.jpg" \
  -F "field=image1"
```

### POST `/api/showcase/like`
Лайк/анлайк. Атомарная операция.

```bash
# +1 лайк
curl -X POST http://SERVER:8899/api/showcase/like \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"id": "sc-123", "delta": 1}'

# -1 (убрать лайк)
curl -X POST ... -d '{"id": "sc-123", "delta": -1}'
```

### POST `/api/showcase/bulk-delete`
Массовое удаление + удаление медиа-файлов.

```bash
curl -X POST http://SERVER:8899/api/showcase/bulk-delete \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"ids": ["sc-123", "sc-456", "sc-789"]}'
```

### POST `/api/showcase/bulk-category`
Массовое присвоение категорий.

```bash
# Добавить категорию (не убирая существующие)
curl -X POST http://SERVER:8899/api/showcase/bulk-category \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"ids": ["sc-123", "sc-456"], "category": "action", "action": "add"}'

# Убрать категорию
curl -X POST ... -d '{"ids": ["sc-123"], "category": "action", "action": "remove"}'

# Заменить все категории на одну
curl -X POST ... -d '{"ids": ["sc-123"], "category": "emotion", "action": "set"}'
```

---

## 3. Dual Image (2-in-1)

Двойные генерации: 2 фото людей → одна общая сцена.

### POST `/api/dual/generate`
Генерация из 2 фото. Multipart form.

```bash
curl -X POST http://SERVER:8899/api/dual/generate \
  -H "Authorization: Bearer TOKEN" \
  -F "image1=@person1.jpg" \
  -F "image2=@person2.jpg" \
  -F "prompt=Two people on the beach, couple in love, golden hour" \
  -F "worker_url=http://154.57.34.82:16274" \
  -F "worker_auth=jupyter_token"
```

**Что происходит:**
1. Оба фото кропаются до 9:16
2. В workflow патчатся Node 1 (Photo 1) и Node 2 (Photo 2) — URL на наш сервер
3. ImageStitch склеивает 2 фото
4. Flux 2 img2img с ReferenceLatent генерит новую сцену
5. Результат: одно изображение с обоими людьми

### GET/POST/DELETE `/api/dual`, `/api/dual/{id}`
CRUD для dual items. Dual items хранятся в основном `showcase.json` с `type: "dual"`.

### POST `/api/dual/bulk-delete`
Массовое удаление dual items.

---

## 4. iOS Catalog

Управление каталогом для iOS приложения. Структура: табы → секции → items (ссылки на showcase).

### Структура данных
```json
{
  "tabs": {
    "main": {
      "sections": [
        {
          "id": "trending",
          "name": "Trending",
          "icon": "flame.fill",
          "pinned": true,
          "items": [
            {"id": "sc-123", "tags": ["trending"], "sort_order": 0},
            {"id": "sc-456", "tags": ["trending", "hot"], "sort_order": 1}
          ]
        }
      ]
    },
    "photo": {"sections": [...]},
    "video": {"sections": [...]}
  }
}
```

### GET `/api/ios/catalog`
Получить сырые данные каталога (admin).

### POST `/api/ios/catalog`
Перезаписать каталог полностью.

### POST `/api/ios/catalog/auto-populate`
**Автозаполнение** — собирает каталог из существующих категорий и showcase items.

```bash
curl -X POST http://SERVER:8899/api/ios/catalog/auto-populate \
  -H "Authorization: Bearer TOKEN"
```

**Response:**
```json
{
  "ok": true,
  "stats": {
    "video": {"sections": 6, "items": 134},
    "photo": {"sections": 6, "items": 27},
    "main": {"sections": 4, "items": 41}
  }
}
```

**Логика:**
- `video` tab ← video categories + все video showcase items
- `photo` tab ← img2img categories + все img2img items
- `main` tab ← Trending (top 20 по лайкам), New (20 последних), dual categories
- Uncategorized items → секция "Без категории"

### POST `/api/ios/catalog/section`
Добавить секцию.

```bash
curl -X POST http://SERVER:8899/api/ios/catalog/section \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"tab": "video", "name": "My Section", "icon": "star"}'
```

### POST `/api/ios/catalog/section/delete`
Удалить секцию.

```bash
curl -X POST http://SERVER:8899/api/ios/catalog/section/delete \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"tab": "video", "section_id": "my_section"}'
```

### POST `/api/ios/catalog/reorder`
Изменить порядок секций или items.

```bash
# Порядок секций
curl -X POST http://SERVER:8899/api/ios/catalog/reorder \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"tab": "video", "sections": ["trending", "action", "emotion", "other"]}'

# Порядок items внутри секции
curl -X POST ... \
  -d '{"tab": "video", "section_id": "action", "items": ["sc-789", "sc-123", "sc-456"]}'
```

### POST `/api/ios/catalog/item/add`
Добавить showcase item в секцию.

```bash
curl -X POST http://SERVER:8899/api/ios/catalog/item/add \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"tab": "video", "section_id": "trending", "showcase_id": "sc-123", "tags": ["trending"]}'
```

### POST `/api/ios/catalog/item/remove`
Убрать item из секции.

### POST `/api/ios/catalog/item/tag`
Переключить тег на item (toggle). Доступные теги: `trending`, `new`, `featured`, `hot`.

```bash
curl -X POST http://SERVER:8899/api/ios/catalog/item/tag \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"tab": "main", "section_id": "trending", "showcase_id": "sc-123", "tag": "hot"}'
```

### GET `/api/ios/catalog/export/json`
Скачать JSON с локальными путями `media/filename.ext` (для ZIP бандла).

```bash
curl -o ios_catalog.json http://SERVER:8899/api/ios/catalog/export/json \
  -H "Authorization: Bearer TOKEN"
```

**Пример item в JSON:**
```json
{
  "id": "sc-123",
  "name": "Fire Effect",
  "type": "video",
  "source_image": "media/sc_123.jpg",
  "video_url": "media/sc_123.mp4",
  "split_preview": "media/sc_123_split.jpg",
  "prompt": "person catches fire..."
}
```

### GET `/api/ios/catalog/export/zip`
Скачать ZIP: `catalog.json` + папка `media/` со всеми файлами.

```
ios_catalog.zip
├── catalog.json
└── media/
    ├── sc_123.jpg
    ├── sc_123.mp4
    ├── sc_123_split.jpg
    └── ...
```

---

## 5. iOS Public API (без авторизации)

Для iOS приложения. Не требует токена.

### GET `/api/ios/public/catalog`
Полный каталог с серверными URL.

```bash
curl http://SERVER:8899/api/ios/public/catalog
```

**Response:** та же структура что и admin catalog, но:
- Items resolved (полные данные из showcase)
- URL = `http://SERVER:8899/showcase/filename.ext` (прямые ссылки)

### GET `/api/ios/public/template/{id}`
Один шаблон со всеми деталями.

```bash
curl http://SERVER:8899/api/ios/public/template/sc-1774011702081
```

**Response:**
```json
{
  "id": "sc-1774011702081",
  "name": "Fire Effect",
  "type": "video",
  "prompt": "person catches fire, dramatic lighting...",
  "source_image": "http://SERVER:8899/showcase/sc_123.jpg",
  "generated_image": "http://SERVER:8899/showcase/sc_123_output.png",
  "video_url": "http://SERVER:8899/showcase/sc_123.mp4",
  "split_preview": "http://SERVER:8899/showcase/sc_123_split.jpg",
  "likes": 15,
  "image_prompt_positive": "...",
  "image_prompt_negative": "...",
  "video_prompt_positive": "...",
  "video_prompt_negative": "...",
  "generation_sec": 45.2,
  "cost_usd": 0.0312
}
```

---

## 6. Auto Creator (Grok AI)

Бесконечный конвейер: Grok придумывает промпты → генерит → сохраняет в каталог.

### GET `/api/auto/status`
```json
{
  "running": true,
  "current_job_id": "auto-1774618600-abc123",
  "total_generated": 42,
  "errors": 3,
  "queue_log": [
    {"id": "sc-123", "name": "Viking Warrior", "status": "done", "ts": 1774618700},
    {"status": "error", "error": "Grok timeout", "ts": 1774618650}
  ]
}
```

### POST `/api/auto/start`
Запустить конвейер.

```bash
curl -X POST http://SERVER:8899/api/auto/start \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "worker_url": "http://154.57.34.82:16274",
    "worker_auth": "jupyter_token",
    "template_id": "flux2-wan22-i2v",
    "target_category": "action"
  }'
```

**Параметры:**
| Field | Default | Description |
|-------|---------|-------------|
| `worker_url` | required | URL воркера vast.ai |
| `worker_auth` | "" | Jupyter token |
| `template_id` | "flux2-wan22-i2v" | Шаблон генерации |
| `target_category` | "" | Категория сценариев (пусто = рандом) |

**Доступные категории для `target_category`:**
`outfit`, `profession`, `male`, `female`, `era`, `emotion`, `cringe`, `tiktok`, `cartoon`, `action`

**Что делает конвейер:**
1. Берёт рандомное фото из `dataset/` (485 фото)
2. Grok AI генерит промпты из 16M комбинаций (outfit × setting × action × hair)
3. Кропает фото 9:16
4. Отправляет на GPU воркер
5. Сохраняет результат в showcase
6. Повторяет пока не остановлен

### POST `/api/auto/stop`
Остановить конвейер.

---

## 7. GPU Templates

Шаблоны для GPU генерации — описание модели, весов, workflow.

### GET `/api/templates`
```json
{
  "templates": [
    {
      "id": "flux2-wan22-i2v",
      "name": "Flux 2 img2img + Wan 2.2 I2V",
      "vast_template_hash": "b0eb4a914bfe6083ab77ae93dd969f48",
      "workflow_file": "image_flux2_60GB.json",
      "weights": ["text_encoders/umt5_xxl.safetensors", "..."],
      "params": {"stage1_flux2": {...}, "stage2_wan22": {...}}
    }
  ]
}
```

### POST/PUT/DELETE `/api/templates`, `/api/templates/{id}`
CRUD для GPU шаблонов.

### GET `/api/vast-launch/{id}`
Получить ready-to-paste аргументы для запуска на vast.ai.

```bash
curl http://SERVER:8899/api/vast-launch/flux2-wan22-i2v \
  -H "Authorization: Bearer TOKEN"
```

**Response:**
```json
{
  "vast_template_hash": "b0eb4a914bfe6083ab77ae93dd969f48",
  "disk_gb": 100,
  "provisioning_url": "https://raw.githubusercontent.com/.../flux2_wan22_i2v.sh",
  "launch_args": "-p 1111:1111 -p 8080:8080 ...",
  "weights_count": 10,
  "total_weights_gb": 58.8
}
```

---

## 8. Worker Management

### GET `/api/worker`
Статус текущего GPU воркера.

```json
{
  "status": "ready",
  "instance_id": 33196812,
  "gpu": "H200",
  "dph": 1.5,
  "public_ip": "154.57.34.82",
  "base_url": "http://154.57.34.82:16274",
  "comfy_url": "http://154.57.34.82:16174",
  "uptime_sec": 3600.0,
  "idle_sec": 120.0,
  "idle_timeout_sec": 300
}
```

**Статусы:** `idle` → `starting` → `ready` → `busy` → `stopping`

### POST `/api/worker/destroy`
Принудительно уничтожить воркер.

---

## 9. Vast.ai Debug

### GET `/api/debug/instances`
Все инстансы на vast.ai.

### POST `/api/debug/instances/stop`
Остановить инстанс (сохранить диск).
```json
{"instance_id": 33196812}
```

### POST `/api/debug/instances/destroy`
Уничтожить инстанс.

### POST `/api/debug/instances/bulk`
Массовое действие.
```json
{"instance_ids": [123, 456], "action": "destroy"}
```

### GET `/api/debug/offers`
Поиск GPU офферов. `?gpu=H200`

### GET `/api/debug/logs`
Логи системы. `?level=error&limit=100`

### GET `/api/debug/config`
Текущая конфигурация сервера.

---

## 10. Categories

Категории для каждого типа контента.

### GET `/api/categories`
```bash
# Video categories
curl http://SERVER:8899/api/categories -H "Authorization: Bearer TOKEN"

# Img2Img categories
curl "http://SERVER:8899/api/categories?type=img2img" -H "Authorization: Bearer TOKEN"

# Dual categories
curl "http://SERVER:8899/api/categories?type=dual" -H "Authorization: Bearer TOKEN"
```

### POST `/api/categories`
```json
{"name": "Fantasy", "id": "fantasy", "icon": "bi-stars", "type": "video"}
```

### DELETE `/api/categories/{id}`
```bash
curl -X DELETE "http://SERVER:8899/api/categories/fantasy?type=video" \
  -H "Authorization: Bearer TOKEN"
```

---

## 11. Dashboard

### GET `/api/dashboard`
Метрики по всем генерациям.

```json
{
  "total_jobs": 250,
  "done_jobs": 230,
  "error_jobs": 20,
  "avg_generation_sec": 42.5,
  "avg_boot_sec": 180.0,
  "total_cost_usd": 15.2300,
  "jobs_timeline": [...],
  "worker_timeline": [...]
}
```

---

## 12. Workflows & Weights

### GET `/api/workflows`
Список workflow файлов.

### GET `/api/workflows/{name}`
Содержимое workflow JSON.

### POST `/api/workflows`
Загрузить workflow (multipart, поле `file`).

### GET `/api/weights`
Реестр известных весов (HuggingFace).

---

## 13. System

### GET `/api/health` (public)
```json
{"status": "ok", "templates_count": 5, "worker": {...}, "jobs_total": 250}
```

### GET `/api/version`
```json
{
  "version": "2.7.0",
  "github_url": "https://github.com/martinroot/vastai_wan22",
  "changelog": "...",
  "commits": ["abc1234 feat: ...", "..."],
  "tags": ["v1.0.0", "v2.7.0"]
}
```

### GET `/api/jobs`
Список последних jobs (генераций).

### GET `/api/jobs/{id}`
Статус конкретного job с debug info.

---

## Медиа-файлы

Все медиа доступны по прямым URL:
```
http://SERVER:8899/showcase/filename.jpg
http://SERVER:8899/showcase/filename.mp4
```

Папка `/showcase/` публичная (без авторизации) — GPU воркеры скачивают оттуда исходные изображения.

---

## Типы контента

| Type | Flow | Input | Output |
|------|------|-------|--------|
| `video` | Flux 2 img2img → Wan 2.2 I2V | 1 фото + 4 промпта | Изображение + Видео 81 кадр |
| `img2img` | Flux 2 img2img | 1 фото + промпт | Изображение |
| `dual` | 2× LoadImage → ImageStitch → Flux 2 | 2 фото + промпт | Изображение |

---

## Ошибки

Все ошибки возвращаются в формате:
```json
{"error": "описание ошибки"}
```

HTTP коды:
- `200` — OK
- `201` — Created
- `400` — Bad Request (отсутствуют обязательные поля)
- `401` — Unauthorized (нет токена)
- `404` — Not Found
- `409` — Conflict (дубликат)
- `500` — Internal Error

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORTAL_USER` | `admin` | Логин |
| `PORTAL_PASS` | `gpu2026` | Пароль |
| `VAST_API_KEY` | — | Ключ Vast.ai |
| `VAST_GPU_NAME` | `H200` | Тип GPU |
| `VAST_MAX_DPH_TOTAL` | `10` | Макс $/час |
| `IDLE_TIMEOUT_SEC` | `300` | Таймаут простоя (5 мин) |
| `XAI_API_KEY` | — | Ключ xAI (Grok) |
| `XAI_MODEL` | `grok-3-mini-fast` | Модель Grok |
| `SERVER_IP` | auto-detect | IP сервера для public URL |
