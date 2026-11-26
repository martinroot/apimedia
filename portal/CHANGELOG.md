# Changelog

## [Unreleased] - 2026-09-21

### Onboarding Sets and moderation visibility
- Added `funcam` and `cartoon` onboarding sets with four screens each, uploaded screen artwork, corrected left-to-right ordering, and English copy.
- Added manual onboarding screen library in the editor: previously uploaded screens can be searched and reused next to `С диска` without changing the current screen text.
- Added per-set visibility control with an eye icon. `Funcam` and `Cartoon` are hidden from buyers and public onboarding APIs but remain visible in the admin portal for moderation; hidden direct requests fall back to `default`.
- Added visual onboarding-set cards to the buying page and filtered hidden sets out of buyer options.
- Added `visible` support to onboarding create/update APIs and public set filtering.
- Marked the moderation presets from `hidden_templates.json` as `hidden: true` in `ios_catalog.json` without deleting them; verified they are absent from the public catalog.

### Fake generation for onboarding preloaded photos
- **`fake_cache.json`**: a photo sha256 (dual: both shas) → per-preset cached result. Only hashes listed here are ever answered from cache — a user's own upload can never match
- **Emulated run**: a hit skips GPU/Grok entirely, sleeps `FAKE_GEN_DELAY_SEC` (15s since the onboarding trial became a video; 6s before that), then serves the cached files. The client is unchanged: it uploads, polls `/api/jobs/{id}` and gets an ordinary `done` job with `result_url`
- **Cost 0**: `cost_usd=0`, `generation_sec` = the emulated delay, MySQL `generations.step='fake'`
- **Telegram**: the usual before/after message, prefixed `-=FAKE GENERATE=-`, method `♻️ Кэш (без генерации)`, `💰 $0.000`
- **Self-filling**: the first real result for a registered photo+preset is captured on completion (`_fake_cache_store` in `_record_gen_stats`), so a newly registered photo pays once
- **`fakecache.py`**: `--seed <job_id>` (register + cache that job's result), `--add <sha> "name"`, `--on/--off`, `--refresh`, `--drop`; bare call lists registrations and serve counts
- Seeded with `b78d53f5…` (onboarding preloaded #1) + preset `i2i-1774522432034`
- **Client parity is the contract**: the faked job polls through `queued → generating → done` like a real one, carries the same keys (incl. `_prompts_sent`, `split_preview`, and no `video_url` on img2img) and the same value types. `fake` and the photo-hash labels are stripped from `/api/jobs/{id}` so the response is indistinguishable
- **Onboarding trial switched to `sc-1786367887327` (Birthday Fireworks, video)** on 2026-08-19, replacing `i2i-1774522432034`; `flow` auto-derives to `video`. The cached answer is the team-voted variant 2 (job `sc-1787156368-8e49d1`)
- **Registry is re-read on every access**: the service used to hold `fake_cache.json` in memory and write a stale copy back, undoing `fakecache.py` edits made while it ran. `_load_fake_cache` now reloads on mtime and `_save_fake_cache` re-reads-then-patches, so CLI edits take effect with no restart and are never clobbered
- **`qa_onboarding.py`**: walks onboarding the way the app does — reads the live set, resolves the funnel's preset, posts the preloaded photo, asserts the answer was free, fast, the registered files, and that no internal key leaked
- **`qa_fake.py --compare-with <job_id>`**: diff against a real job that already ran instead of paying for another one (a video leg costs $0.32)
- **`qa_fake.py`**: replays a recorded iOS request from `raw_requests.jsonl` down both paths — registered photo (cached) and unregistered photo (real generation) — and diffs submit response, status sequence, key sets, value types, `result` shape and the served media. Run it after touching either path

## [Unreleased] - 2026-08-17

### Raw request log
- **`raw_requests.jsonl`**: every request to `/api/showcase/generate` and `/api/dual/generate` is appended untruncated — `generations.request_json` caps at 4000 chars and cuts the prompts it is needed for
- **Snapshot before rewriting**: fields are captured right after multipart parsing, so the video-prompt substitution, the 9:16 crop and the dual image2 swap stay visible as differences instead of overwriting what the client sent
- **Per-entry flags**: `client_preset_id` vs `resolved_preset_id`, `preset_match`, `video_prompt_source` (client|db), `video_equals_image`, `field_lens`, headers minus cookie/authorization
- **`rawlog.py`**: CLI reader — `--stats`, `--with-preset`, `--no-preset`, `--dup-prompt`, `--show <job_id>`, `-s ios`. Used to watch for the app release that starts sending `preset_id`
- **No HTTP endpoint**: `/api/debug/*` is unauthenticated and these lines carry user IPs and full prompts; read the file on the host
- Rotates to `raw_requests.jsonl.1` at 200 MB

## [2.7.0] - 2026-03-30

### Worker Auto-Start — Full Rewrite
- **GPU priority ladder**: B200 → H200 → H100 (fallback), 1 GPU, VRAM ≥ 140GB, max $3.5/hr
- **Template updated**: `e6c5ad164d71fe4740db66fa7eccd48e` (flux2-wan22-i2v-foley with HunyuanFoley audio)
- **Disk**: 200GB (up from 100GB), to fit Flux 2 + Wan 2.2 + Foley weights
- **Find existing instance**: on startup checks vast.ai for already-running instances before creating new
- **Offer search**: switched to `cloud.vast.ai/api/v0/bundles/` GET (returns all offers, not just 1)
- **Multi-offer retry**: tries all matching offers in price order, logs each attempt
- **verified_only removed**: was blocking all H200/B200 offers (none have verified=True currently)

### Worker Stability
- **Idle timer**: 15 min idle → auto-stop (up from 5 min)
- **Idle timer fix**: no longer destroys worker during active jobs — checks EASY_JOBS + manager.jobs for active statuses before countdown
- **attach fix**: `api_worker_attach` now accepts both `bearer_token` and `worker_auth` field names
- **Status fix**: `job["status"] = "generating"` now set correctly after health check passes (was stuck at `waiting_health` during actual generation)

### Easy API
- **Foley audio output**: `result_audio` field in `/api/easy/result` (`.flac` file)
- **Output type detection**: iterates `outputs[]` list and classifies by extension (image/video/audio)
- **Public routes**: `/api/easy/catalog` and `/easy` added to no-auth public list

### Fixes
- `metrics.json` write permission error (non-blocking, fixed chmod)
- Worker health poll: bearer token auth (full 64-char jupyter_token, not truncated)
- `num_gpus: eq: 1` + `gpu_ram: gte: 140000` filters prevent renting multi-GPU or low-VRAM machines

## [2.0.0] - 2026-03-19

### Showcase Catalog
- **Premium showcase catalog** — карточки 9:16, визуальный каталог эффектов
- **Split preview** — одна картинка: левая половина = исходное фото, правая = результат генерации (склейка через Pillow)
- **Hover-анимация** — при наведении показывается полное исходное фото → темнеет 1.5с → стартует видео на всю карточку
- **Responsive grid** — 6/5/4/3/2 колонок в зависимости от экрана
- **Detail modal** — клик на карточку: все 4 промпта, время генерации, стоимость, видео

### Showcase Creator
- **Creator page** — загрузка фото + 4 промпта (image pos/neg, video pos/neg)
- **Выбор воркера** — dropdown с активными vast.ai инстансами (из API) или auto-boot
- **Worker auth** — поддержка jupyter token для ручных воркеров
- **Auto crop/resize** — любое фото автоматически кропается по центру и ресайзится до 496x882 (9:16)
- **Workflow patching** — промпты инжектятся в ноды ComfyUI (Flux 2: 68:6, Wan: 132:93, 132:89)
- **Image через URL** — воркер сам скачивает картинку с нашего сервера (как в pupupu.py)
- **Seed randomization** — каждая генерация уникальна
- **Debug panel** — раскрывающаяся секция с полной информацией: worker URL, health check, generate status, content-type, response body

### Vast Launch Page
- **Vast Launch page** — выбрать шаблон → получить готовые launch args для vast.ai
- **Copy button** — копирование аргументов в один клик
- **Step-by-step инструкция** — как вручную оттестить шаблон на vast.ai
- **Template info** — hash, disk, weights count, provisioning URL, GitHub ссылка

### Templates & Workflows
- **Flux 2 + Wan 2.2 I2V combo** — двухступенчатый пайплайн (~60GB)
- **Provisioning scripts** вынесены в отдельный репо `martinroot/template_vast`
- **Hash fix** — Flux 2 шаблон: `b0eb4a914bfe6083ab77ae93dd969f48`
- **Workflow** `image_flux2_60GB.json` — Flux2Scheduler + ReferenceLatent + dual KSampler
- **Setup script** `flux2_wan22_i2v.sh` — Wan 2.2 (hf download) + Flux 2 (wget с HF token)

### Fixes
- LoadImage node patching — автоматическая замена хардкод filename на URL
- `/showcase/` сделан публичным (воркер скачивает картинку без авторизации)
- Обработка non-JSON ответов от воркера (502/HTML)
- Health check перед генерацией
- ComfyUI port discovery через vast.ai instances API
- Force 496x882 resolution в Wan I2V ноде

## [1.1.0] - 2026-03-19

### Added
- **Flux 2 + Wan 2.2 I2V combo template** — two-stage pipeline: Flux 2 Dev img2img (reference latent) → Wan 2.2 I2V video generation. ~60GB total weights
- **Flux 2 weights** added to registry: mistral_3_small text encoder (bf16), flux2_dev_fp8mixed diffusion model, flux2-vae, Flux 2 Turbo LoRA (8-step)
- **Setup script** `flux2_wan22_i2v.sh` — downloads all Flux 2 + Wan 2.2 weights from HuggingFace
- **Workflow** `image_flux2_60GB.json` — ComfyUI API workflow with Flux2Scheduler, ReferenceLatent, dual KSampler passes
- **Versions page** on portal with changelog, git commits, GitHub links
- **Version API** endpoint `/api/version` — returns version, changelog, commits, tags

### Pipeline: Flux 2 img2img → Wan 2.2 I2V
```
Input Photo → Scale to 1MP → Flux 2 img2img (reference latent, guidance=4)
  → Modified image (SaveImage)
  → Wan 2.2 I2V (496x1008, 81 frames, dual KSampler high+low noise)
  → Output Video (16fps)
```

## [1.0.0] - 2026-03-19

### Added
- **Web Portal** with Bootstrap 5 dark theme and sidebar navigation
- **Authentication** — login/password protection (cookie + Bearer token)
- **Dashboard** — real-time GPU metrics: generation time, boot time, cost per job, charts (Chart.js)
- **Templates Catalog** — visual cards with Before/After previews, tags, specs
- **Template Manager** — full CRUD: create/edit/delete templates with weights, workflow, params configuration
- **Weights Registry** — known HuggingFace model weights for Wan 2.2 I2V and T2V pipelines
- **Workflows Manager** — upload/view ComfyUI workflow JSON and setup scripts
- **Test Runner** — upload image + prompt, run GPU generation on vast.ai, track progress, view results
- **Worker Manager** — view GPU worker status, IP, uptime, idle timer, force destroy
- **Debug Pages** — live logs viewer, vast.ai instances/offers browser, config viewer
- **API Reference** — full REST API documentation page
- **REST API (port 8899)** — complete API for programmatic access to all features
- **Vast.ai Integration** — auto-rent H200 GPU, health checks, idle auto-destroy (5 min)
- **Wan 2.2 I2V workflow** — ComfyUI workflow with dual-pass sampling (high+low noise), 4-step LightX2V LoRA
- **Wan 2.2 T2V template** — text-to-video experimental template
- **Setup scripts** — wan22_v2.sh (I2V weights), wan22.sh (T2V weights)
