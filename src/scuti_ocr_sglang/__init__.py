"""scuti_ocr_sglang: an async client library for an SGLang server running Baidu's Unlimited OCR 2."""

from .client import OcrResult, SGLang
from .download import download
from .server import (
    BUILDS,
    DEFAULT_BUILD,
    HF_REPO,
    REVISION,
    SERVED_NAME,
    server_command,
    server_env,
)

__all__ = [
    "BUILDS",
    "DEFAULT_BUILD",
    "HF_REPO",
    "OcrResult",
    "REVISION",
    "SERVED_NAME",
    "SGLang",
    "download",
    "server_command",
    "server_env",
]
