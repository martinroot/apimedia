# Cardio OpenRouter API

Standalone service, intentionally independent from `api.py` and the Motionfy portal application. Copy `cardio_api.py` to another server with its environment variables.

## Run

```bash
export OPENROUTER_API_KEY='[REDACTED]'
export CARDIO_AUTH_TOKEN='[REDACTED]'
export CARDIO_HOST='127.0.0.1'
export CARDIO_PORT='8898'
python3 cardio_api.py
```

Public base: `https://portal.motionfy.app/cardio/`
Admin page: `https://portal.motionfy.app/cardio/` (model/prompt/photo tester)
Endpoint: `POST https://portal.motionfy.app/cardio/v1/ai/chat`
Logs: `GET https://portal.motionfy.app/cardio/admin/logs` (metadata only)
Health: `GET https://portal.motionfy.app/cardio/health`

The request body is the OpenRouter `model` + `messages` format. Allowed models default to:

- `google/gemini-2.5-flash-lite` — основной vision-кандидат для еды
- `openai/gpt-6-luna` — альтернативный vision/text
- `qwen/qwen3-vl-30b-a3b-instruct` — vision
- `openai/gpt-5-nano` — дешёвый text/vision
- `google/gemini-3.1-flash-lite` — сложные случаи

Override with comma-separated `CARDIO_ALLOWED_MODELS`. The service forwards the validated body unchanged, keeps the OpenRouter key server-side, limits request/image size and rate, and never logs request bodies or images.

For public HTTPS, put a reverse proxy in front of this standalone process, for example `/cardio/v1/ai/chat` → `127.0.0.1:8898/v1/ai/chat`. The app endpoint can then be `https://portal.motionfy.app/cardio/v1/ai/chat` without changing this service.
