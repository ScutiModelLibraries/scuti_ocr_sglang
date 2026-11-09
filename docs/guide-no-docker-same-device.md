# OCR_SGLang_Model: without Docker

**Not supported on Windows.** Baidu's SGLang server runs on Linux only, so the `run.bat` Run option only reports that (Deploy and Build the release ZIP work) and the
parity docs list it as Docker-only. The steps below are for a Linux machine (or WSL2 with GPU support) with an NVIDIA GPU.
They follow the `Dockerfile` and have **never been run**.

## Requirements
- Linux, an NVIDIA GPU and driver, CUDA 12.6 with `nvcc` (SGLang compiles some kernels at run time).
- Python 3.10 (Baidu's wheel is built for it) and uv.
- Internet for admin Download (about 7 GB) and online version checks; loading itself is local only.
- Baidu tested an 80 GB A800 and names no smaller card.

## Steps
```bash
cd OCR_SGLang_Model
uv sync --python 3.10 --no-dev
# Baidu's SGLang build is not on PyPI: the wheel is in their Hugging Face repository.
uv run python -c "import sys; from huggingface_hub import hf_hub_download; print(hf_hub_download('baidu/Unlimited-OCR-2', sys.argv[1], local_dir='/tmp/wheel'))" "wheel/sglang-0.5.20.dev13+g75b9b06b02-py3-none-any.whl"
uv pip install /tmp/wheel/wheel/sglang-0.5.20.dev13+g75b9b06b02-py3-none-any.whl pymupdf==1.27.2.2 fastokens==0.3.2
uv run python src/app.py
```
Check the wheel name and versions against the `Dockerfile` before running; they are the ones it uses.

## Settings
`python src/app.py --dotenv` loads `.env` in this folder (copy `.env.example`) and prints the names it loaded, never the values; a real environment variable wins over it. Without `--dotenv` (and `run.bat` has no Run on Windows) `.env` is not read:

| Variable | Default | Effect |
|---|---|---|
| `SERVICE_HOST` | `127.0.0.1` | Bind address. Use `0.0.0.0` only if other devices must reach it. |
| `SERVICE_PORT` | `29260` | Port. |
| `SERVICE_ADMIN_PASSWORD` | empty | Unlocks `/admin/` and requires tokens on every call but `/health`. Empty = no auth. |
| `SERVICE_MODELS_DIR` | `/models` in Docker | Where the weights are kept. Point it at a folder you own. |

The SGLang flags are on the admin Settings card and are read when the service starts.

## Check
```bash
curl http://127.0.0.1:29260/health
```
`ready` is `false` until SGLang has loaded the model.

## Stop
Ctrl+C. Do not run this and the Docker stack together: both use port 29260.

Before first inference, follow [Downloaded weights](guide-web-ui.md#downloaded-weights): open `/admin/` → Updates → Download. Startup never downloads weights.
