# Changelog

## Unreleased

- `run.bat` loads `.env` from the service folder for a local run: it passes `--dotenv`, the service prints which variable names it loaded (never the values), and a real environment variable still wins. A plain `python src/app.py` and Docker never read `.env`.
- Untracked folders now start with `.` or `_`: `zip_versions/` is `_zip_versions/`. A local `voices`, `tem_code` or `zip_versions` folder from an older checkout needs renaming by hand.
- `run.bat` is now a menu (run the service, deploy, build the release ZIP) and `run.bat run|deploy|zip` skips it. `tools/deploy.bat`, `tools/make_zip.bat` and `tools/deploy.local.example.bat` are gone; the local deploy target is `tools/deploy.local.ini` (copy `tools/deploy.local.example.ini`).
- Admin page: **Connect to this service** card with the addresses other services can use (this page's address, same PC, Docker network, `host.docker.internal`) and every endpoint, each with a Copy button.
- Admin **Try it** panel: descriptor-driven public API requests, live text streams, JSON/media output, status and latency, cancellation and redacted curl. Auth choice (b): pasted public token stays in memory; normal scope, limits and caches apply. Shared `web/playground.js` is copied across all model and tool services.

- Compose: `sglm_lb` (nginx, single upstream) now publishes the port, so the front door matches the other model services. Still one replica and no replica setting; the proxy does not buffer requests or replies, so large images and `stream: true` pass straight through. `nginx.conf` is published to `live`.
- Docker: `.dockerignore` keeps `.git`, `.venv`, tests and local state out of the build context (the same file in every model service).
- `src/updates.py` is now the copy shared with the other model services; this service passes its own admin-page texts.

## 0.1.0

- First version: Baidu's SGLang server for Unlimited OCR 2 runs as a child process of this service, behind the admin page, tokens, rate limits, metrics, settings and update checks shared with the other model services.
- `POST /v1/chat/completions` and `GET /v1/models` are forwarded to SGLang, streams included. Baidu's no-repeat n-gram logit processor is added to requests that send `custom_params`.
- SGLang flags and the page-window variables are settings; `POST /admin/restart` restarts the child; a weights update restarts it too.
- Not yet run on a GPU host: the Dockerfile has never been built.
