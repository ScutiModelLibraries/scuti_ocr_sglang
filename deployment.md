# Deploying SGLangModel

SGLangModel is one HTTP service (port 9210) that runs Baidu's Unlimited OCR 2 on SGLang. `sglm_lb` (nginx) publishes the port and passes calls to the one `sglm` container.

## Requirements

- Linux with Docker Compose v2, an NVIDIA GPU, the NVIDIA driver and the NVIDIA Container Toolkit. Baidu tested an A800 with
  80 GB and states no smaller size; the image is large (CUDA devel base, torch and SGLang).
- Port 9210 free (`SGLM_PORT`).
- Internet at the first build (Baidu's SGLang wheel comes from the `baidu/Unlimited-OCR-2` repository on Hugging Face) and at
  the first start (about 7 GB of weights).

## Settings

| Variable | Default | What it does |
|---|---|---|
| `SGLM_ADMIN_PASSWORD` | empty | Unlocks `/admin/`; with it set, every call except `/health` needs a token. Empty = no auth. |
| `SGLM_PORT` | `9210` | Port `sglm_lb` publishes. |
| `SGLM_NUM_THREAD` | none | Starting value for the CPU threads card. Changes nothing else. |

The other options are on the admin Settings card; `.env.example` lists the matching variables.

## Start

```bash
cp .env.example .env     # set SGLM_ADMIN_PASSWORD
docker compose up -d --build
docker compose logs -f sglm
```

`sglm_lb` (nginx) publishes the port and passes calls to the one `sglm` container. Keep it at one replica: a second copy would load the model again on the same GPU.

`/health` shows `ready: false` until SGLang has loaded the model. Open `http://<host>:9210/admin/` and create a token for each
caller (Reader saves it as a connection on its admin page).

## Memory

The SGLang flags come from Baidu's README. If loading or a long document runs out of GPU memory, in this order: lower *Prefill
tokens per step*, keep *Attention bias chunk* at 64, lower *GPU memory share*, lower *Pages per window*. Restart the service after
changing them. The container gets `shm_size: 16gb` because Baidu's server passes large crop tensors through `/dev/shm`.

## Updating

`git pull` then `docker compose up -d --build`. A new model release: press **Download new weights** on the Updates card.
The Dockerfile pins the SGLang wheel name (`SGLANG_WHEEL` build argument); a new model release may need a new wheel.
`tools/deploy.bat` publishes the `live` branch and pushes `.env` to the server.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `/health` stays `ready: false` | `docker compose logs sglm`. First start: still downloading or loading. Otherwise out of GPU memory or no GPU visible. |
| The build fails at the wheel step | The wheel path in the Hugging Face repository changed. Set `SGLANG_WHEEL` in the Dockerfile to the new file name. |
| 503 "The SGLang server is not ready yet" | Same cause as `ready: false`. |
| 413 | The request is over *Largest request*. |
| 429 | Too many calls wait (*Calls allowed to wait*) or the token's rate is used up; see `Retry-After`. |
| The child keeps restarting | It crashes at start; read the log above the restart line. The service tries again every 5 seconds. |


## Releasing

A plain publish (`tools\deploy.bat` option 1) only updates the `live` branch. For a release set `VERSION` (and `pyproject.toml` to the same number), commit, then run `tools\deploy.bat` option R or `py tools\publish_live.py --release`. `tools\make_zip.bat` then builds `zip_versions\SGLangModel-<VERSION>.zip`.

## Verify with Try it

After deployment, open `/admin/` and use **Try it** with a public service token to exercise the deployed public route. It uses normal scope, admission/rate limits and cache behavior, so busy or unauthorized requests remain visible as HTTP errors. No new environment setting or admin-to-public auth bypass is introduced. Deploy the complete `web/` directory, including `playground.js`. See [the web UI guide](docs/guide-web-ui.md#try-it-send-a-real-request) for input formats, limits and token handling.
