# syntax=docker/dockerfile:1
# Needs an NVIDIA GPU, the host driver and the NVIDIA Container Toolkit. UNTESTED: written from Baidu's README
# (github.com/baidu/Unlimited-OCR) without a GPU host to build it on. The devel image is here because SGLang's kernels
# (triton, flashinfer) can compile at run time and need nvcc.
FROM nvidia/cuda:12.6.3-devel-ubuntu22.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends python3.10 python3.10-venv python3.10-dev build-essential curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /usr/local/bin/uv
ENV SERVICE_WEB_DIR=/app/web SERVICE_TOKENS_FILE=/data/tokens.json SERVICE_MODELS_DIR=/models HF_HOME=/models SERVICE_HOST=0.0.0.0 \
    PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv UV_PYTHON=python3.10 PATH="/opt/venv/bin:$PATH"
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
# Baidu's SGLang build is not on PyPI: the wheel is in their Hugging Face repository (and in their GitHub repository
# through Git LFS). The versions are the ones the README names.
ARG SGLANG_WHEEL=wheel/sglang-0.5.20.dev13+g75b9b06b02-py3-none-any.whl
RUN python -c "import sys; from huggingface_hub import hf_hub_download; print(hf_hub_download('baidu/Unlimited-OCR-2', sys.argv[1], local_dir='/tmp/wheel'))" "$SGLANG_WHEEL" > /tmp/wheel.path \
    && uv pip install "$(cat /tmp/wheel.path)" pymupdf==1.27.2.2 fastokens==0.3.2 \
    && rm -rf /tmp/wheel /tmp/wheel.path
COPY src ./src
COPY web ./web

ENV SERVICE_PORT=29260
EXPOSE 29260
CMD ["python", "src/app.py"]
