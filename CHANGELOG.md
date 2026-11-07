# Changelog

## Unreleased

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
