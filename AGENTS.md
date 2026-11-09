# OCR_SGLang_Model

Baidu's SGLang server for Unlimited OCR 2 on the GPU, behind the shared model-service admin page, tokens and settings. Port 29260, env prefix `SERVICE_`, token prefix `sglm_`. Its caller is `AI/ToolServices/Reader`.

## Agent instructions
This file is the one instruction file for every coding agent; `CLAUDE.md` only imports it (`@AGENTS.md`). Edit this file, never `CLAUDE.md`.

## Commands (from this folder, venv `.venv`, managed by uv)
- Install: `uv sync` (`winget install astral-sh.uv` if uv is missing)
- Test: `uv run pytest -q` (no GPU or sglang needed: the child is a sleeping Python process and SGLang is a fake). Set `UV_CACHE_DIR=.uv_cache UV_LINK_MODE=copy`.
- Run: `docker compose --env-file .env.compose up -d --build` (no native Windows run: the `run.bat` Run option only reports that; Deploy and ZIP work)

## Rules
- Load downloaded weights only. Startup, warm-up and inference never download; only the authenticated Updates Download callback may fetch weights. Missing weights keep health/admin available and inference returns 503 with an admin Download hint.
- Follow the `model-service-parity` skill. `web/index.html`, `src/tokens.py`, `src/settings.py`, `src/updates.py` and `.dockerignore` are copies shared with the other model services (`python tools/check_sync.py`).
- The service launches `python -m sglang.launch_server` as a child process (`src/engine.py`) with the flags and `SGLANG_UOCR_*` variables from Baidu's README. Keep them in step with that README when Baidu changes it.
- The Dockerfile has never been built and the child has never started on a GPU host. Say so in the docs until that is done.
- One replica only: the service owns one SGLang process and the GPU, so there is no replica setting and `ocr_sglang_model_lb` (nginx) has a single upstream.
