# Cardio API — перенос на отдельный сервер

## Назначение

Cardio — самостоятельный backend-прокси к OpenRouter для приложений, которым нужен единый server-side AI API. Он не импортирует Motionfy `api.py` и может быть перенесён отдельно.

```text
app / iOS backend
        ↓ HTTPS
Cardio API
        ↓ server-side key
OpenRouter
```

## Файлы для переноса

Минимальный комплект:

- `cardio_api.py` — API service;
- `cardio_admin.html` — admin/test UI;
- `CARDIO_API.md` — API reference;
- `CARDIO_TRANSFER.md` — этот runbook;
- `cardio_requirements.txt` — Python dependencies;
- `cardio.env.example` — env template without secrets;
- `cardio.service.example` — systemd example;
- `cardio_nginx.conf.example` — nginx example.

Не переносить:

- `.cardio.env`;
- реальные OpenRouter keys;
- production logs;
- request bodies/images;
- local cache или credentials из другого сервера.

## Runtime

- Python 3;
- standalone process;
- default bind: `127.0.0.1:8898`;
- reverse proxy должен публиковать HTTPS;
- service user должен иметь доступ только к каталогу Cardio и env.

## Environment

Создать на новом сервере защищённый env-файл, например `/etc/cardio/cardio.env`:

```text
OPENROUTER_API_KEY=[REDACTED]
CARDIO_AUTH_TOKEN=[REDACTED]
CARDIO_HOST=127.0.0.1
CARDIO_PORT=8898
CARDIO_ALLOWED_MODELS=google/gemini-2.5-flash-lite,openai/gpt-6-luna,qwen/qwen3-vl-30b-a3b-instruct,openai/gpt-5-nano,google/gemini-3.1-flash-lite
CARDIO_RATE_LIMIT=60
CARDIO_MAX_BODY_MB=12
```

Права:

```bash
chmod 600 /etc/cardio/cardio.env
chown cardio:cardio /etc/cardio/cardio.env
```

Ключ OpenRouter не должен попасть в HTML, iOS, Git, ZIP, process logs, Telegram или response body.

## Установка

```bash
sudo useradd --system --home /opt/cardio --shell /usr/sbin/nologin cardio
sudo mkdir -p /opt/cardio
sudo chown -R cardio:cardio /opt/cardio

python3 -m venv /opt/cardio/.venv
/opt/cardio/.venv/bin/pip install -r /opt/cardio/cardio_requirements.txt
```

Скопировать исходные файлы в `/opt/cardio`, затем проверить:

```bash
/opt/cardio/.venv/bin/python -m py_compile /opt/cardio/cardio_api.py
```

## Systemd

Создать `/etc/systemd/system/cardio.service` по примеру `cardio.service.example`:

```ini
[Unit]
Description=Cardio OpenRouter API
After=network-online.target
Wants=network-online.target

[Service]
User=cardio
Group=cardio
WorkingDirectory=/opt/cardio
EnvironmentFile=/etc/cardio/cardio.env
ExecStart=/opt/cardio/.venv/bin/python /opt/cardio/cardio_api.py
Restart=always
RestartSec=5
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

Запуск:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now cardio.service
sudo systemctl status cardio.service --no-pager
```

## Nginx/HTTPS

Использовать отдельный hostname, например `cardio.example.com`, либо path prefix:

```nginx
server {
    listen 443 ssl http2;
    server_name cardio.example.com;

    client_max_body_size 12M;

    location / {
        proxy_pass http://127.0.0.1:8898;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Для production включить TLS через certbot/managed certificate и проверить:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

## API

### Health

```bash
curl -fsS https://cardio.example.com/health
```

### AI request

```bash
curl -X POST https://cardio.example.com/v1/ai/chat \
  -H 'Authorization: Bearer [REDACTED]' \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "google/gemini-2.5-flash-lite",
    "messages": [
      {"role":"user","content":"Return a short health check."}
    ]
  }'
```

Точный формат body — OpenRouter `model + messages`, разрешённые модели проверяются сервером.

## Security checklist

- [ ] новый OpenRouter key создан отдельно от старого сервера;
- [ ] `CARDIO_AUTH_TOKEN` уникален;
- [ ] auth включён перед публикацией;
- [ ] endpoint доступен только по HTTPS;
- [ ] rate limit включён;
- [ ] размер body ограничен;
- [ ] request body, images и secrets не пишутся в логи;
- [ ] admin UI закрыт дополнительной auth/VPN/IP allowlist;
- [ ] CORS ограничен нужными origins;
- [ ] systemd service работает не от root;
- [ ] env mode `600`;
- [ ] есть backup unit/nginx/env location в защищённом хранилище.

## Smoke test после переноса

1. `GET /health` возвращает OK.
2. Запрос без auth получает `401`.
3. Запрос с auth и разрешённой моделью проходит.
4. Запрещённая модель отклоняется.
5. Слишком большой body отклоняется.
6. В логах нет prompt, image и OpenRouter key.
7. Перезапуск systemd автоматически поднимает сервис.
8. HTTPS certificate валиден.

## Что не переносится автоматически

- старый hostname и DNS;
- TLS certificates;
- OpenRouter key;
- auth token;
- firewall rules;
- monitoring/alerts;
- historical logs;
- Motionfy portal integration.

После переноса приложение должно получить новый endpoint и отдельный auth token. Не переиспользовать секреты Motionfy Portal, Telegram или Hermes.
