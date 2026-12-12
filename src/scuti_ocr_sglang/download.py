"""Download Baidu's Unlimited-OCR-2 weights into a folder."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from .server import BUILDS, DEFAULT_BUILD, HF_REPO, REVISION

_ALLOW_PATTERNS = (
    "config.json",
    "generation_config.json",
    "model-00001-of-00002.safetensors",
    "model-00002-of-00002.safetensors",
    "model.safetensors.index.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "modeling_unlimitedocr.py",
    "configuration_deepseek_v2.py",
    "modeling_deepseekv2.py",
    "deepencoder.py",
    "conversation.py",
    "packing_patch.py",
    "dash_attention.py",
    "_sparse_base_impl.py",
    "sparse_gather_triton.py",
    "sparse_gather_e2e_triton.py",
    "wheel/*.whl",
)


async def download(folder: str | os.PathLike, build: str = DEFAULT_BUILD) -> Path:
    """Snapshot-download the weights of `build` into `folder` and return `folder`."""
    if build not in BUILDS:
        raise ValueError(f"Unknown build {build!r}; expected one of {BUILDS!r}")
    try:
        from huggingface_hub import snapshot_download
    except ImportError as error:
        raise RuntimeError("huggingface-hub is required for download()") from error
    target = Path(folder)
    try:
        await asyncio.to_thread(
            snapshot_download,
            HF_REPO,
            revision=REVISION,
            local_dir=str(target),
            allow_patterns=list(_ALLOW_PATTERNS),
        )
    except Exception as error:
        raise RuntimeError(f"Failed to download {HF_REPO}") from error
    return target
