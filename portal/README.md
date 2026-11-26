# GPU Templates Portal

Web-portal and REST API for managing GPU video generation templates on [vast.ai](https://vast.ai).

Built for **Wan 2.2 Image-to-Video** and **Text-to-Video** pipelines running on ComfyUI with H200 GPUs.

## Quick Start

```bash
# Install dependencies
pip3 install aiohttp

# Run portal (port 8899)
cd /var/www/html/gpu-portal
python3 api.py

# Or with custom credentials
PORTAL_USER=admin PORTAL_PASS=mypass python3 api.py
```

Open: `http://YOUR_IP:8899`
Default login: `admin` / `gpu2026`

---

## Architecture

```
┌─────────────────────────────────────────────┐
│              GPU Portal (port 8899)          │
│                                              │
│  ┌──────────┐  ┌───────────┐  ┌──────────┐  │
│  │ Web UI   │  │  REST API │  │  Worker   │  │
│  │ Bootstrap│  │  /api/*   │  │  Manager  │  │
│  │ SPA      │  │           │  │           │  │
│  └────┬─────┘  └─────┬─────┘  └─────┬─────┘  │
│       │              │              │         │
│       └──────────────┴──────────────┘         │
│                      │                        │
└──────────────────────┼────────────────────────┘
                       │
              ┌────────▼────────┐
              │   vast.ai API   │
              │                 │
              │  ┌───────────┐  │
              │  │ H200 GPU  │  │
              │  │ ComfyUI   │  │
              │  │ Worker    │  │
              │  └───────────┘  │
              └─────────────────┘
```

## How It Works — Step by Step

### 1. Template Setup

Templates define what model/pipeline to run on GPU. Each template has:

| Field | Description |
|-------|-------------|
| `id` | Unique slug (e.g. `wan22-i2v`) |
| `name` | Display name |
| `vast_template_hash` | Vast.ai Docker template hash |
| `workflow_file` | ComfyUI workflow JSON (uploaded to `/workflows/`) |
| `setup_script` | Shell script to download model weights on worker boot |
| `weights` | List of required model files (safetensors) |
| `params` | Generation params: width, height, steps, cfg, sampler, etc. |
| `experimental` | Flag for untested templates |

**To create a new template:**
1. Go to **Templates** page in sidebar
2. Click **New Template**
3. Fill in fields, paste weights list, select workflow file
4. Save — template appears in Catalog

### 2. Weights & Workflows

**Weights** — safetensors model files downloaded from HuggingFace on worker boot:
- `text_encoders/` — CLIP/T5 text encoders
- `diffusion_models/` — UNet diffusion models (14B FP8)
- `vae/` — VAE decoder
- `loras/` — LoRA adapters (LightX2V 4-step)

**Workflows** — ComfyUI API-format JSON files defining the generation pipeline.
Upload new workflows on the **Workflows** page.

Current workflows:
- `wan22_i2v.json` — Image-to-Video with dual KSampler (high noise → low noise)
- `wan22_v2.sh` — Setup script for I2V weights
- `wan22.sh` — Setup script for T2V weights

### 3. Running a Test

1. Go to **Test Run** or click **Test** on a catalog card
2. Select template
3. Upload input image
4. Enter prompt (English)
5. Click **Run Test**

**What happens behind the scenes:**

```
[1] Job queued
     ↓
[2] Worker Manager checks if GPU worker is running
     ↓
[3] If no worker → searches vast.ai offers for H200 GPU
     ↓
[4] Rents cheapest available machine → creates instance
     ↓
[5] Waits for instance ports (API:8288, ComfyUI:8188)
     ↓
[6] Polls /health endpoint until worker is ready
     ↓
[7] Sends workflow JSON + image to /generate/sync
     ↓
[8] Waits for generation result
     ↓
[9] Downloads output video from ComfyUI /view endpoint
     ↓
[10] Job marked as done, result shown in browser
```

**After test:**
- Worker stays idle for **5 minutes** waiting for next job
- If no new jobs → worker is auto-destroyed (saves money)
- Metrics recorded: generation time, boot time, cost

### 4. Worker Lifecycle

```
idle → starting → ready → busy → ready → (idle 5min) → stopping → destroyed
```

- **Only 1 machine** at a time (portal test mode)
- Uses label prefix `gpu-portal-test` — does NOT touch other vast.ai instances
- Worker page shows: status, GPU, IP, uptime, API URL, ComfyUI URL

### 5. Dashboard

Real-time metrics collected from all test jobs:
- Jobs done / errors count
- Average / min / max generation time
- Average boot time (first job includes GPU rental)
- Cost per job and total cost
- Time-series charts

### 6. Debug Tools

- **Logs** — all system events with level filter (info/warn/error)
- **Vast.ai** — browse your instances and search GPU offers live
- **Config** — current runtime configuration values

---

## REST API

Base URL: `http://YOUR_IP:8899`

Auth: `Authorization: Bearer <token>` (get token from POST `/api/login`)

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/login` | Login `{username, password}` → `{token}` |
| GET | `/api/health` | Health check (public) |
| GET | `/api/templates` | List templates |
| GET | `/api/templates/{id}` | Get template |
| POST | `/api/templates` | Create template |
| PUT | `/api/templates/{id}` | Update template |
| DELETE | `/api/templates/{id}` | Delete template |
| GET | `/api/weights` | Known weights registry |
| GET | `/api/workflows` | List workflow files |
| POST | `/api/workflows` | Upload workflow (multipart) |
| POST | `/api/test` | Run test (multipart: template_id, image, prompt) |
| GET | `/api/jobs` | List jobs |
| GET | `/api/jobs/{id}` | Job status + result |
| GET | `/api/worker` | Worker status |
| POST | `/api/worker/destroy` | Force destroy worker |
| GET | `/api/dashboard` | Metrics data |
| GET | `/api/debug/logs` | Debug logs |
| GET | `/api/debug/instances` | Vast.ai instances |
| GET | `/api/debug/offers` | GPU offers search |
| GET | `/api/debug/config` | Config values |

### Example: Run test via API

```bash
# Login
TOKEN=$(curl -s http://HOST:8899/api/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"gpu2026"}' | jq -r .token)

# Run test
curl -X POST http://HOST:8899/api/test \
  -H "Authorization: Bearer $TOKEN" \
  -F "template_id=wan22-i2v" \
  -F "prompt=slowly turns head, cinematic" \
  -F "image=@photo.png"

# Check job status
curl http://HOST:8899/api/jobs/JOB_ID \
  -H "Authorization: Bearer $TOKEN"
```

---

## File Structure

```
gpu-portal/
├── api.py              # Main server (aiohttp, port 8899)
├── index.html          # SPA portal (Bootstrap 5 dark)
├── login.html          # Login page
├── templates.json      # Templates database
├── metrics.json        # Metrics/dashboard data
├── VERSION             # Current version
├── CHANGELOG.md        # Version history
├── README.md           # This file
├── .gitignore
├── workflows/
│   ├── wan22_i2v.json  # ComfyUI I2V workflow
│   ├── wan22_v2.sh     # I2V weights setup
│   └── wan22.sh        # T2V weights setup
├── uploads/            # Uploaded test images (gitignored)
└── results/            # Generated outputs (gitignored)
```

## Wan 2.2 Pipeline

**Image-to-Video (I2V):**

```
Input Image → LoadImage
                 ↓
CLIP TextEncoder → Positive/Negative prompts
                 ↓
WanImageToVideo → latent (640x640, 81 frames)
                 ↓
KSampler Pass 1 (high noise model + LoRA, shift=5.0)
                 ↓
KSampler Pass 2 (low noise model + LoRA, shift=5.0)
                 ↓
VAE Decode → frames
                 ↓
CreateVideo (16 fps) → SaveVideo (.mp4)
```

**Models used:**
- `umt5_xxl_fp8_e4m3fn_scaled.safetensors` — Text encoder (4.9 GB)
- `wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors` — UNet high noise (14.5 GB)
- `wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors` — UNet low noise (14.5 GB)
- `wan_2.1_vae.safetensors` — VAE (0.2 GB)
- `wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors` — 4-step LoRA (1.2 GB)
- `wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors` — 4-step LoRA (1.2 GB)

---

## Configuration

Environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `PORTAL_USER` | `admin` | Login username |
| `PORTAL_PASS` | `gpu2026` | Login password |
| `VAST_API_KEY` | — | Vast.ai API key |
| `VAST_TEMPLATE_HASH_ID` | `e82521...` | Docker template hash |
| `VAST_GPU_NAME` | `H200` | GPU to rent |
| `VAST_MAX_DPH_TOTAL` | `10` | Max $/hr per GPU |
| `IDLE_TIMEOUT_SEC` | `300` | Worker idle timeout (5 min) |

---

## License

Private project. All rights reserved.
