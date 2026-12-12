# scuti-ocr-sglang

An async client library for Baidu's SGLang server running Unlimited OCR 2. It is a
library, not a service: no web server, admin page, tokens, settings files, or Docker.
The user starts the SGLang server themselves; this library only talks to it.

## Layout

- `src/scuti_ocr_sglang/__init__.py` — exports the public names.
- `src/scuti_ocr_sglang/server.py` — `HF_REPO`, `REVISION`, `SERVED_NAME`, `BUILDS`, `DEFAULT_BUILD`, `server_env()`, `server_command()`, `ngram_processor()`.
- `src/scuti_ocr_sglang/client.py` — the `SGLang` client and `OcrResult`.
- `src/scuti_ocr_sglang/download.py` — `download()`.
- `pyproject.toml` — hatchling, `requires-python = ">=3.12"`, dependencies `httpx>=0.27` and `huggingface-hub`.

## Rules

- Public inference and download calls are `async`. Heavy packages are imported
  inside functions so importing the package stays fast; `httpx` is the one allowed
  transport dependency and is imported at top level.
- Errors are standard: `ValueError` on bad input, `RuntimeError` when the server
  fails or answers without text; chain the cause.
- No shared base package and no imports from LocalRouter; copying a small helper
  is fine.
- This library has never been run against a real SGLang server.
