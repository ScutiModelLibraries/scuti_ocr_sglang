# SGLangModel

Baidu's SGLang server for Unlimited OCR 2 on the GPU, behind the shared model-service admin page, tokens and settings. Port 9210, env prefix `SGLM_`, token prefix `sglm_`. Its caller is `AI/ToolServices/UnlimitedOCR`.

## Agent instructions
This file is the one instruction file for every coding agent; `CLAUDE.md` only imports it (`@AGENTS.md`). Edit this file, never `CLAUDE.md`.

## Rules
- Follow the `model-service-parity` skill. `web/index.html`, `src/tokens.py`, `src/settings.py`, `src/updates.py` and `.dockerignore` are copies shared with the other model services (`python tools/check_sync.py`).
- The service launches `python -m sglang.launch_server` as a child process (`src/engine.py`) with the flags and `SGLANG_UOCR_*` variables from Baidu's README. Keep them in step with that README when Baidu changes it.
- The Dockerfile has never been built and the child has never started on a GPU host. Say so in the docs until that is done.
- Tests run on Windows without sglang: the child is a sleeping Python process and SGLang is a fake. Run `uv run pytest -q` with `UV_CACHE_DIR=.uv_cache UV_LINK_MODE=copy` set.
- One replica only: the service owns one SGLang process and the GPU, so there is no replica setting and `sglm_lb` (nginx) has a single upstream.
