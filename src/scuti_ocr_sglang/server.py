"""Server-side helpers: flags and environment for Baidu's SGLang Unlimited OCR 2 server."""

from __future__ import annotations

HF_REPO = "baidu/Unlimited-OCR-2"
REVISION = "cb16b920ec2249c4b280f3aa67942e00b5099122"
SERVED_NAME = "Unlimited-OCR-2"

BUILDS = ("bf16",)
DEFAULT_BUILD = "bf16"


def server_env(*, page_window: int = 10, max_page_tokens: int = 20000, sam_bias_mb: int = 64) -> dict[str, str]:
    """The SGLANG_UOCR_* variables of Baidu's README, with callable parameters replacing fixed values.

    page_window == 0 disables the document limit and keeps both page windows at 10, as the old
    service did (`page_window or 10`).
    """
    return {
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "SGLANG_UOCR_EANABLE_DOC_LIMIT": "1" if page_window > 0 else "0",  # spelled as in the README
        "SGLANG_UOCR_DOC_GUNDAM_PAGE_WINDOW": str(page_window or 10),
        "SGLANG_UOCR_DOC_BASE_PAGE_WINDOW": str(page_window or 10),
        "SGLANG_UOCR_MAX_PAGE_TOKENS": str(max_page_tokens),
        "SGLANG_OPT_UOCR_SAM_REL_POS_BIAS_MB": str(sam_bias_mb),
        "SGLANG_UOCR_SHM_WRAP_MODEL_DATA": "1",
        "SGLANG_UOCR_SHM_WRAP_MIN_MB": "1",
        "SGLANG_VLM_CACHE_SIZE_MB": "0",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
    }


def server_command(
    model_path: str,
    *,
    python: str = "python",
    port: int = 10000,
    mem_fraction: float = 0.7,
    max_running: int = 64,
    max_prefill_tokens: int = 2048,
) -> list[str]:
    """`python -m sglang.launch_server ...` with the flags of Baidu's README, starting with the
    given python and binding 127.0.0.1."""
    return [
        python, "-m", "sglang.launch_server",
        "--model-path", model_path, "--served-model-name", SERVED_NAME,
        "--chat-template", "unlimited-ocr", "--tokenizer-backend", "fastokens", "--tokenizer-worker-num", "8",
        "--mem-fraction-static", str(mem_fraction), "--max-running-requests", str(max_running),
        "--max-prefill-tokens", str(max_prefill_tokens),
        "--enable-custom-logit-processor", "--enable-streaming-session", "--allow-auto-truncate", "--disable-radix-cache",
        "--mm-preprocess-cache-size-mb", "0",
        "--cuda-graph-backend-decode", "full", "--cuda-graph-max-bs-decode", "64",
        "--cuda-graph-backend-prefill", "full", "--cuda-graph-max-bs-prefill", "16384",
        "--cuda-graph-bs-prefill", "1024", "2048",
        "--cuda-graph-config", '{"prefill": {"backend": "full", "full_prefill_max_req": 64}}',
        "--host", "127.0.0.1", "--port", str(port),
    ]


def ngram_processor() -> str | None:
    """Baidu's no-repeat n-gram logit processor as SGLang wants it (a string); None when the sglang
    package is not importable."""
    try:
        from sglang.srt.sampling.custom_logit_processor import DeepseekOCRNoRepeatNGramLogitProcessor

        return DeepseekOCRNoRepeatNGramLogitProcessor.to_str()
    except Exception:
        return None
