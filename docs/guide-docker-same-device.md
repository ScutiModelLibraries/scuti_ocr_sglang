# SGLangModel: Docker Desktop on this PC

Run Baidu Unlimited OCR 2 on Baidu's SGLang server (NVIDIA GPU, Linux) in Docker Desktop on the machine you work on, so other programs on it can call it.

## Requirements
- Docker Desktop with Compose v2 (Windows: WSL2 backend).
- An NVIDIA GPU with a current driver, and GPU support in Docker Desktop. Check it: `docker run --rm --gpus all nvidia/cuda:12.6.0-base-ubuntu24.04 nvidia-smi` must print your card.
- This is untested. Baidu's README tests an 80 GB A800 and names no smaller card, so a small laptop GPU will probably run out of memory while loading. The image was never built (see `deployment.md`).
- Internet on the first start (about 7 GB of weights).

## Steps
1. Configure. In `SGLangModel/`:
   ```bash
   cp .env.example .env
   ```
   Set `SGLM_ADMIN_PASSWORD` (empty = no auth and no admin page, fine for a local test). Leave `SGLM_PORT=9210`.
2. Start:
   ```bash
   docker compose up -d --build
   ```
   The first start downloads about 7 GB of weights into the `models` volume. `sglm_lb` starts only after the service is healthy
   (up to 600 s grace). Watch with `docker compose ps` and `docker compose logs -f sglm`.
3. Check:
   ```bash
   curl http://127.0.0.1:9210/health
   ```
   `ready` is `false` until the model has loaded, then `true`.
4. Open the admin page: `http://127.0.0.1:9210/admin/` (see [guide-web-ui.md](guide-web-ui.md)) and make a token for each caller.
5. Try a call:
   ```bash
   curl http://127.0.0.1:9210/v1/models -H "X-Internal-Token: sglm_..."
   ```
   Expect the model list.
6. Callers connect to the published port. The caller holds the URL and token:
   - Caller on the host: `http://127.0.0.1:9210`.
   - Caller in another Docker stack on the same host: `http://host.docker.internal:9210`.

## Daily use
```bash
docker compose ps          # state
docker compose logs -f sglm
docker compose down        # stop (the weights volume is kept)
docker compose up -d --build && docker compose restart sglm_lb   # after a code change
```

## Problems
| Symptom | Fix |
|---|---|
| `address already in use` on 9210 | Another copy (`run.bat`, or the same stack on another compose project) is running. Stop it or change `SGLM_PORT`. |
| `/health` shows `ready: false` for minutes | First start: the weights are downloading or loading. Check `docker compose logs -f sglm`. |
| 401 Invalid token | The caller's token is missing or revoked; make one on `/admin/`. |

| Container restarts in a loop | Out of GPU memory. Lower `SGLM_MEM_FRACTION` on the Settings card or free the GPU. |
