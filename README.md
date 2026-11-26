# APIMedia

Source tree for the APIMedia / Motionfy web properties. All future edits should be committed and pushed to this repository.

## Layout

- `site/` — static catalog served at `apimedia.live` (`index.html`, `app.js`, `styles.css`, `register/`, `data.json`, static `api/` JSON endpoints).
- `admin/` — admin panel (`index.html`, `admin.js`, `admin.css`, `server.py`, generation script).
- `portal/` — aiohttp backend on port 8899 (`api.py`, `api_v2.py`, HTML pages, config JSON, docs, ComfyUI workflows, helper scripts).
- `deploy/` — deploy scripts, nginx site configs, `motionfy-portal.service` systemd unit.
- `data/` — catalog import helpers and SQL/manifests (`download_media.py`, `fill_sizes.py`, `import.sql`, `media_manifest.txt`, `media_registry.sql`, `sizes.sql`).

## Secrets

No credentials are stored in this repository. All API keys, Telegram bot tokens and database passwords were removed from source defaults and must be supplied through environment variables / `portal.env` on the server. Files matching `.env`, `*.env` and `*.bak*` are ignored.

When deploying, create the env file on the VPS with mode `600` and never commit it.

## Large assets

Media, showcase files, uploads, generated results, GeoIP databases and full restore tarballs are deliberately excluded. They live only on the VPS under `/var/www/...` and `/home/claudeg/portal/...` and are restored separately.

## Deploy

See `deploy/` for the scripts and service definition used on the VPS (`146.103.41.33`).
