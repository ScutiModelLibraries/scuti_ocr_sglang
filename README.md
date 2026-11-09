# OCR_SGLang_Model

Baidu's [Unlimited OCR 2](https://github.com/baidu/Unlimited-OCR) (MIT license), served over HTTP. The container runs
Baidu's SGLang server on an **NVIDIA GPU** as a child process and puts the same admin page, tokens, rate limits, metrics,
settings and update checks in front of it as `DSC_Laya_Model`, `CNV_MiniCPM52B_Model`, `CNV_BitNet2B_Model`, `TTS_Piper_Model`,
`TTS_Paradee_Model` and `IMG_TEM_Model`. Callers speak SGLang's OpenAI-compatible chat API; the project
`ToolServices/Reader` is the caller that turns PDFs and images into those requests.

A token's *projects* list on the admin page limits the models it may use; there is one model, `unlimited-ocr-2`.

> **Not run yet.** Written from Baidu's README without a GPU host. The Dockerfile has never been built and the SGLang child
> has never been started by this code; the tests use a stand-in process and a fake SGLang. Baidu tested an A800 with 80 GB
> and states no smaller size.

## API

| Call | What it does |
|---|---|
| `POST /v1/chat/completions` | Forwarded to SGLang as it is, streams included (`"stream": true`). The body is Baidu's: page images as `image_url` items with `data:` URLs, the text `<PAGE><image>...Multi page parsing.`, `max_tokens`, `images_config`, `custom_params`. |
| `GET /v1/models` | SGLang's model list (`Unlimited-OCR-2`). |
| `GET /health` | `{"status": "ok", "model", "ready", "num_thread"}`; `ready` is true when SGLang answers. No token needed. |
| `POST /admin/restart` | Admin password. Stops the child and starts it again. |

A request that sends `custom_params` without `custom_logit_processor` gets Baidu's no-repeat n-gram processor added by
this service, so callers need no sglang wheel. Errors: 413 over the *Largest request* setting, 429 when too many calls wait
or the token's rate is used up, 503 when SGLang is not ready (it takes minutes to load), SGLang's own status otherwise.

```bash
curl -H "X-Internal-Token: sglm_..." -H "Content-Type: application/json" -d @request.json http://<host>:29260/v1/chat/completions
```

## Admin page

`/admin/` (password `SERVICE_ADMIN_PASSWORD`): tokens with model scope, rate limit and expiry, usage numbers, the CPU threads
card (only a number kept for the page), the Settings card and the Updates card. Settings marked "applies after a restart"
are SGLang flags (model, GPU memory share, requests at once, prefill tokens, page window, page token cap, attention bias
chunk) and the start-with-the-service switch: they are read when the service starts. **Check now** compares the Hub
revision of `baidu/Unlimited-OCR-2` with the last one downloaded here; **Download new weights** downloads it into the
models volume and restarts the child. `/metrics` (admin password) is Prometheus text per token; `sglm_request_seconds` is
a histogram of how long each `/v1` call took.

## Run

Weights load only from downloaded files. An empty installation still serves `/admin/` and `/health` with `ready: false`; inference returns 503. Open `/admin/` → **Updates** → **Download** before the first inference. Checks run online without downloading; only an admin Download replaces weights and reloads replicas.

```bash
docker compose --env-file .env.compose up -d --build        # http://<host>:29260, needs the NVIDIA Container Toolkit
```

Linux with an NVIDIA GPU only: `run.bat` is the usual menu, but its Run option only reports that SGLang does not run on Windows; Deploy and Build the release ZIP work. See `deployment.md`.

## Tests

```bash
uv sync
uv run pytest
```

## Limits worth knowing

- One replica behind `ocr_sglang_model_lb` (nginx, the same front door as the other model services). The container owns one SGLang process and the GPU; SGLang batches requests itself, so do not scale `ocr_sglang_model`.
- The admin Download installs about 7 GB, and loading takes minutes: `/health` shows `ready: false` until then.
- Changing an SGLang flag setting needs a service restart (`docker compose restart ocr_sglang_model`); `POST /admin/restart` only
  restarts the child with the flags the service started with.
- The rate limit and the in-flight cap are per service.

## Try it from the admin page

Open `/admin/` and use **Try it** to call the public API with a service token held only in memory. Runs use normal token scopes, limits and caches; the panel shows HTTP status, latency, responses, cancellation and a curl equivalent with a token placeholder. See [the web UI guide](docs/guide-web-ui.md#try-it-send-a-real-request).

OCR sends an image and prompt as an OpenAI-style multimodal message to `POST /v1/chat/completions`, using model `unlimited-ocr-2`. JSON results are formatted and forwarded SSE is appended live when streaming is selected. Image request data URLs are required by the public API; image and audio responses use Blob URLs. The token's projects list must permit `unlimited-ocr-2`. OCR_SGLang_Model still requires its Linux GPU backend.

## Documentation

- [Purpose: input, output and what it is for](docs/purpose.md)
- [Deployment](deployment.md)
- [Changelog](CHANGELOG.md)
- [Docker on another machine](docs/guide-docker-deployment-device.md)
- [Docker on this PC](docs/guide-docker-same-device.md)
- [Run without Docker](docs/guide-no-docker-same-device.md)
- [Test it from the command line](docs/guide-cli.md)

## Admin pages and navigation

Open `/admin/` and sign in. Overview opens first; each sidebar destination has its own URL fragment and supports browser Back/Forward and direct links:

- `#overview`: health, model readiness, replicas, active tokens and request counts.
- `#playground`: service-specific request forms and streamed or media responses.
- `#tokens`: create, edit, expire and revoke scoped access tokens.
- `#runtime`: CPU threads where supported, replica information and live/restart settings.
- `#updates`: check versions and explicitly download weights.
- `#connections`: caller addresses and public endpoints.
- `#models` and `#voices`: project models and cloned voices, shown only when supported.

Collapse/Expand switches between labeled sidebar and icon rail on desktop and mobile. The non-secret sidebar preference is saved per service in this browser. Navigation preserves form drafts and active Playground requests; sign-out still clears credentials and cancels work. Page names appear once in the main header. No preview data or cross-service selector ships in the real admin UI. Existing authentication, quotas, settings precedence and explicit-download policy remain in effect.
