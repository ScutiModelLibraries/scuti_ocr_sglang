# OCR_SGLang_Model: Docker Desktop on this PC

Run Baidu Unlimited OCR 2 on Baidu's SGLang server (NVIDIA GPU) in Docker Desktop on the machine you work on, so other programs on it can call it. The server only runs in a Linux container, so on Windows this needs the WSL2 backend with GPU support. There is no native Windows run (see [guide-no-docker-same-device.md](guide-no-docker-same-device.md)).

## Requirements

- Docker Desktop with Compose v2 and the WSL2 backend (Windows), or Docker with Compose v2 on a Linux host with the NVIDIA driver and the NVIDIA Container Toolkit. The WSL2 route has never been tried here.
- An NVIDIA GPU with a current driver, and GPU support in Docker Desktop. Check it: `docker run --rm --gpus all nvidia/cuda:12.6.0-base-ubuntu24.04 nvidia-smi` must print your card.
- This is untested. Baidu's README tests an 80 GB A800 and names no smaller card, so a small laptop GPU will probably run out of memory while loading. The image was never built (see [Memory](#memory)).
- Internet at the first build (Baidu's SGLang wheel comes from the `baidu/Unlimited-OCR-2` repository on Hugging Face) and at
  admin Download (about 7 GB of weights).
- Disk: the image is large (CUDA devel base, torch and SGLang).
- Port 29260 free (`SERVICE_PORT`).

## Steps

1. Configure. In `OCR_SGLang_Model/`:
   ```bash
   cp .env.example .env
   ```
   Set `SERVICE_ADMIN_PASSWORD` (empty = no auth and no admin page, fine for a local test). Leave `SERVICE_PORT=29260`.
2. Start:
   ```bash
   docker compose --env-file .env.compose up -d --build
   ```
   The admin Download installs about 7 GB of weights into the `ocr_sglang_model_models` volume. `ocr_sglang_model_lb` starts only after the service is healthy
   (up to 600 s grace). Watch with `docker compose ps` and `docker compose logs -f ocr_sglang_model`.
3. Check:
   ```bash
   curl http://127.0.0.1:29260/health
   ```
   `ready` is `false` until the model has loaded, then `true`.
4. Open the admin page: `http://127.0.0.1:29260/admin/` (see [guide-web-ui.md](guide-web-ui.md)) and make a token for each caller.
5. Try a call:
   ```bash
   curl http://127.0.0.1:29260/v1/models -H "X-Internal-Token: sglm_..."
   ```
   Expect the model list.
6. Callers connect to the published port. The caller holds the URL and token:
   - Caller on the host: `http://127.0.0.1:29260`.
   - Caller in another Docker stack on the same host: `http://host.docker.internal:29260`.

## Settings

| Variable | Default | What it does |
|---|---|---|
| `SERVICE_ADMIN_PASSWORD` | empty | Unlocks `/admin/`; with it set, every call except `/health` needs a token. Empty = no auth. |
| `SERVICE_PORT` | `29260` | Port `ocr_sglang_model_lb` publishes. |
| `SERVICE_NUM_THREAD` | none | Starting value for the CPU threads card. Changes nothing else. |

The other options are on the admin Settings card; `.env.example` lists the matching variables.

## Memory

The SGLang flags come from Baidu's README. If loading or a long document runs out of GPU memory, in this order: lower *Prefill
tokens per step*, keep *Attention bias chunk* at 64, lower *GPU memory share*, lower *Pages per window*. Restart the service after
changing them. The container gets `shm_size: 16gb` because Baidu's server passes large crop tensors through `/dev/shm`.

## Daily use

```bash
docker compose ps          # state
docker compose logs -f ocr_sglang_model
docker compose down        # stop (the weights volume is kept)
docker compose --env-file .env.compose up -d --build && docker compose restart ocr_sglang_model_lb   # after a code change
```

## Problems

| Symptom | Fix |
|---|---|
| `address already in use` on 29260 | Another copy (`run.bat`, or the same stack on another compose project) is running. Stop it or change `SERVICE_PORT`. |
| `/health` shows `ready: false` for minutes | Download weights from the Updates card, then wait for loading. Check `docker compose logs -f ocr_sglang_model`. |
| 401 Invalid token | The caller's token is missing or revoked; make one on `/admin/`. |
| Container restarts in a loop | Out of GPU memory. Lower `SERVICE_MEM_FRACTION` on the Settings card or free the GPU. |
| `/health` stays `ready: false` | `docker compose logs ocr_sglang_model`. Download weights from the Updates card, then wait for loading. Otherwise out of GPU memory or no GPU visible. |
| The build fails at the wheel step | The wheel path in the Hugging Face repository changed. Set `SGLANG_WHEEL` in the Dockerfile to the new file name. |
| 503 "The SGLang server is not ready yet" | Same cause as `ready: false`. |
| 413 | The request is over *Largest request*. |
| 429 | Too many calls wait (*Calls allowed to wait*) or the token's rate is used up; see `Retry-After`. |
| The child keeps restarting | It crashes at start; read the log above the restart line. The service tries again every 5 seconds. |

The load balancer also joins external `citadel_core` as `ocr_sglang_model_lb`. Start the Citadel stack first so that network exists; tool services on it use `http://ocr_sglang_model_lb:29260`. Docker project and API image are `ocr_sglang_model` and `ocr_sglang_model:latest`; persistent volumes have explicit `ocr_sglang_model_*` names. Volume migration and rollback instructions are in [CHANGELOG.md](../CHANGELOG.md).

Before first inference, follow [Downloaded weights](guide-web-ui.md#downloaded-weights): open `/admin/` → Updates → Download. Startup never downloads weights.
