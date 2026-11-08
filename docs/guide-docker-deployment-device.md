# OCR_SGLang_Model: Docker on a deployment machine

Run Baidu Unlimited OCR 2 on Baidu's SGLang server (NVIDIA GPU, Linux) on a separate always-on machine (default `lex@scutiserver1.local`, folder
`/media/ZimaOS-HD/Apps/ModelServices/OCR_SGLang_Model`). Callers reach it over the published port.

## Requirements on the machine

- Docker + Compose v2, and ssh access (root over ssh is refused; use the normal user).
- Linux with an NVIDIA GPU, the NVIDIA driver and the NVIDIA Container Toolkit. Check it: `docker run --rm --gpus all nvidia/cuda:12.6.0-base-ubuntu24.04 nvidia-smi`.
- This service does not belong on a box without a GPU. The default Deploy target (`lex@scutiserver1.local`, ZimaOS) has none, so point `DEPLOY_HOST` and `DEPLOY_DIR` at the GPU machine (see step 1).
- Baidu tested an 80 GB A800 and names no smaller card. The image has never been built here.

## 1. Publish the code (from your PC)

Run `OCR_SGLang_Model\run.bat` and choose **Deploy** (or `run.bat deploy`). Menu:

| Option | Does |
|---|---|
| 1 | Publish code to the `live` branch |
| 2 | Copy your `.env` to the server (one ssh/tar session, one password prompt) |
| 3 | Both |
| 4, 5 | Dry runs of 1 and 2 |
| 6 | chown helper, if option 2 says `Permission denied` |
| R | Release: publish, then tag `VERSION` |

Keep your own target in the git-ignored `tools\deploy.local.ini` (copy `tools\deploy.local.example.ini`), or set
`DEPLOY_HOST`, `DEPLOY_DIR` and `DEPLOY_WEB_PORT` before running. Commit `main` first: publish reads committed `main`.

## 2. First-time setup on the machine

```bash
mkdir -p /media/ZimaOS-HD/Apps/ModelServices
git clone -b live <your-repo-url> /media/ZimaOS-HD/Apps/ModelServices/OCR_SGLang_Model
cd /media/ZimaOS-HD/Apps/ModelServices/OCR_SGLang_Model
```
Create `.env` (deploy option 2 copies yours, or `cp .env.example .env` and edit):
- `SERVICE_ADMIN_PASSWORD`: a real password.
- `SERVICE_PORT=29260` (published on all interfaces; firewall it if the LAN should not reach it, or bind it to
  `127.0.0.1` in the `ports:` line of `ocr_sglang_model_lb` when only callers on the machine need it).

## 3. Start

```bash
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:29260/health
```
The admin Download installs about 7 GB of weights into the `ocr_sglang_model_models` volume; `ocr_sglang_model_lb` waits for a healthy service
(up to 600 s grace).

## 4. Connect callers

1. Open `http://<machine-ip>:29260/admin/`, sign in with the admin password and create one token per caller
   (see [guide-web-ui.md](guide-web-ui.md)).
2. The caller holds the URL and token:
   - Caller on another machine: `http://<machine-ip>:29260`.
   - Caller in a Docker stack on the same machine: `http://host.docker.internal:29260`.
3. Try a call from the machine:
   ```bash
   curl http://127.0.0.1:29260/v1/models -H "X-Internal-Token: sglm_..."
   ```

## Updating

```bash
cd /media/ZimaOS-HD/Apps/ModelServices/OCR_SGLang_Model
git pull
docker compose up -d --build
docker compose restart ocr_sglang_model_lb
```

The Dockerfile pins the SGLang wheel name (`SGLANG_WHEEL` build argument); a new model release may need a new wheel.
`run.bat` (Deploy) publishes the `live` branch and pushes `.env` to the server.

## Releasing

A plain publish (`run.bat`, Deploy, option 1) only updates the `live` branch. For a release set `VERSION` (and `pyproject.toml` to the same number), commit, then run `run.bat`, Deploy, option R or `py tools\publish_live.py --release`. `run.bat`, Build the release ZIP, then builds `_zip_versions\OCR_SGLang_Model-<VERSION>.zip`.

## Problems

| Symptom | Fix |
|---|---|
| Caller cannot reach the service | Check the caller's URL and token, and that `curl http://<machine-ip>:29260/health` works. |
| nginx 502 after an update | `docker compose restart ocr_sglang_model_lb`. |
| Permission denied on push | run.bat Deploy option 6. |
| Port 29260 in use | Another stack on the machine already publishes it. |

Before first inference, follow [Downloaded weights](guide-web-ui.md#downloaded-weights): open `/admin/` → Updates → Download. Startup never downloads weights.
