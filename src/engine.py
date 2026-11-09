"""Runs Baidu's SGLang server for Unlimited OCR 2 as a child process and forwards calls to it.

The child process is `python -m sglang.launch_server` with the flags and SGLANG_UOCR_* variables from Baidu's README
(github.com/baidu/Unlimited-OCR). It listens on a loopback port only; callers reach it through this service, which adds
tokens, rate limits and settings. SGLang comes from Baidu's own wheel (see the Dockerfile) and needs an NVIDIA GPU.

shortcut: one child process per service, so one replica; SGLang batches requests itself. Upgrade with a second service
on another GPU if one card is not enough.
shortcut: no log capture beyond the container log, the child writes to this process's stdout and stderr."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Callable

import httpx

_log = logging.getLogger(__name__)

MODEL_NAME = "unlimited-ocr-2"  # what a token's "projects" list limits
SERVED_NAME = "Unlimited-OCR-2"  # --served-model-name; callers put it in the request's "model" field
INTERNAL_PORT = 10000
HF_REPO = "baidu/Unlimited-OCR-2"


class EngineError(RuntimeError):
    """The call could not be forwarded. `status` is the HTTP status the service maps it to."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def server_env(options: dict[str, Any]) -> dict[str, str]:
    """The SGLANG_UOCR_* variables of Baidu's README, from the settings."""
    return {
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "SGLANG_UOCR_EANABLE_DOC_LIMIT": "1" if options["page_window"] > 0 else "0",  # spelled as in the README
        "SGLANG_UOCR_DOC_GUNDAM_PAGE_WINDOW": str(options["page_window"] or 10),
        "SGLANG_UOCR_DOC_BASE_PAGE_WINDOW": str(options["page_window"] or 10),
        "SGLANG_UOCR_MAX_PAGE_TOKENS": str(options["max_page_tokens"]),
        "SGLANG_OPT_UOCR_SAM_REL_POS_BIAS_MB": str(options["sam_bias_mb"]),
        "SGLANG_UOCR_SHM_WRAP_MODEL_DATA": "1",
        "SGLANG_UOCR_SHM_WRAP_MIN_MB": "1",
        "SGLANG_VLM_CACHE_SIZE_MB": "0",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
    }


def server_command(options: dict[str, Any], port: int = INTERNAL_PORT) -> list[str]:
    """`python -m sglang.launch_server ...` with the flags of Baidu's README."""
    return [
        sys.executable, "-m", "sglang.launch_server",
        "--model-path", options["model_path"], "--served-model-name", SERVED_NAME,
        "--chat-template", "unlimited-ocr", "--tokenizer-backend", "fastokens", "--tokenizer-worker-num", "8",
        "--mem-fraction-static", str(options["mem_fraction"]), "--max-running-requests", str(options["max_running"]),
        "--max-prefill-tokens", str(options["max_prefill_tokens"]),
        "--enable-custom-logit-processor", "--enable-streaming-session", "--allow-auto-truncate", "--disable-radix-cache",
        "--mm-preprocess-cache-size-mb", "0",
        "--cuda-graph-backend-decode", "full", "--cuda-graph-max-bs-decode", "64",
        "--cuda-graph-backend-prefill", "full", "--cuda-graph-max-bs-prefill", "16384",
        "--cuda-graph-bs-prefill", "1024", "2048",
        "--cuda-graph-config", '{"prefill": {"backend": "full", "full_prefill_max_req": 64}}',
        "--host", "127.0.0.1", "--port", str(port),
    ]


def ngram_processor() -> str | None:
    """Baidu's no-repeat n-gram logit processor as SGLang wants it (a string); None when the sglang wheel is not installed."""
    try:
        from sglang.srt.sampling.custom_logit_processor import DeepseekOCRNoRepeatNGramLogitProcessor

        return DeepseekOCRNoRepeatNGramLogitProcessor.to_str()
    except Exception:
        return None


def with_processor(body: bytes, processor: str | None) -> bytes:
    """Adds `custom_logit_processor` to a chat request that sends `custom_params` without one, so callers need no sglang
    wheel. Anything else, and every body that is not a JSON object, passes unchanged."""
    if not processor:
        return body
    try:
        data = json.loads(body)
    except ValueError:
        return body
    if isinstance(data, dict) and data.get("custom_params") and "custom_logit_processor" not in data:
        data["custom_logit_processor"] = processor
        return json.dumps(data).encode()
    return body


def models_dir() -> Path:
    return Path(os.environ.get("SERVICE_MODELS_DIR") or os.environ.get("HF_HOME") or "~/.cache/sglm").expanduser()


def local_model_path(model: str) -> str:
    """Resolve a local directory or cached Hub snapshot without downloading."""
    path = Path(model).expanduser()
    if path.is_dir():
        return str(path.resolve())
    from huggingface_hub import snapshot_download
    try:
        return snapshot_download(model, revision=_cached_sha() if model == HF_REPO else None,
                                 cache_dir=str(models_dir() / "hub"), local_files_only=True)
    except (OSError, ValueError):
        raise EngineError("Model weights are not downloaded. Ask an admin to press Download on the Updates card.", 503) from None


def _revision_file() -> Path:
    return models_dir() / ".sglm-revision"


def _cached_sha() -> str | None:
    """The Hub revision this service last downloaded, or None."""
    try:
        return _revision_file().read_text("utf-8").strip() or None
    except OSError:
        return None


def _remote_sha() -> str:
    from huggingface_hub import HfApi

    return HfApi().model_info(HF_REPO).sha


def _download() -> None:
    """Downloads the newest revision into the Hugging Face cache (HF_HOME) that SGLang reads, and records its hash."""
    from huggingface_hub import snapshot_download

    sha = _remote_sha()
    from progress import hub_blobs, hub_total, tracking

    cache = str(models_dir() / "hub")
    with tracking(HF_REPO, hub_total(HF_REPO, sha), hub_blobs(HF_REPO, cache)):
        snapshot_download(HF_REPO, revision=sha, cache_dir=cache)
    models_dir().mkdir(parents=True, exist_ok=True)
    _revision_file().write_text(sha, "utf-8")


class SGLangEngine:
    """`command` and `env` start the child; every callable and the httpx client are injectable for tests."""

    def __init__(self, command: list[str], env: dict[str, str] | None = None, url: str = f"http://127.0.0.1:{INTERNAL_PORT}", *,
                 http: httpx.AsyncClient | None = None, remote_sha: Callable[[], str] = _remote_sha,
                 cached_sha: Callable[[], str | None] = _cached_sha, download: Callable[[], None] = _download,
                 processor: Callable[[], str | None] = ngram_processor, backoff: float = 5.0) -> None:
        self.model = MODEL_NAME
        self.url = url.rstrip("/")
        self._command, self._env = command, env or {}
        self._http = http or httpx.AsyncClient(timeout=httpx.Timeout(None, connect=10))
        self._remote_sha_of, self._cached_sha_of, self._download_of = remote_sha, cached_sha, download
        self._processor_of = processor
        self._processor: str | None | bool = False  # False = not looked up yet
        self._backoff = backoff
        self._process: asyncio.subprocess.Process | None = None
        self._wanted = False
        self._threads: int | None = None
        self.ready = False  # the child answered its last health probe

    @property
    def num_thread(self) -> int | None:
        return self._threads

    @num_thread.setter
    def num_thread(self, count: int) -> None:
        self._threads = count  # only kept for the admin page; SGLang manages its own threads

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.returncode is None

    async def start(self) -> None:
        """Starts the child process (nothing happens while it runs). It is restarted by `supervise` if it dies."""
        self._wanted = True
        if not self.running:
            command = list(self._command)
            if "--model-path" in command:
                index = command.index("--model-path") + 1
                try:
                    command[index] = await asyncio.to_thread(local_model_path, command[index])
                except EngineError:
                    self.ready = False
                    return
            _log.info("Starting SGLang: %s", " ".join(command[:4]))
            self._process = await asyncio.create_subprocess_exec(*command, env={**os.environ, **self._env, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})

    async def stop(self) -> None:
        self._wanted = False
        self.ready = False
        process, self._process = self._process, None
        if process is not None and process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), 30)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()

    async def restart(self) -> None:
        await self.stop()
        await self.start()

    async def supervise(self) -> None:
        """Keeps the child running and `ready` current. Runs until cancelled."""
        while True:
            if self._wanted and not self.running:
                _log.warning("SGLang is not running; restarting in %.0f s", self._backoff)
                self.ready = False
                await asyncio.sleep(self._backoff)
                if self._wanted:
                    await self.start()
            await self.probe()
            await asyncio.sleep(2)

    async def probe(self) -> bool:
        try:
            self.ready = self.running and (await self._http.get(f"{self.url}/health", timeout=3)).status_code == 200
        except httpx.HTTPError:
            self.ready = False
        return self.ready

    async def close(self) -> None:
        await self.stop()
        await self._http.aclose()

    async def forward(self, path: str, body: bytes | None, content_type: str | None) -> httpx.Response:
        """Sends a call to the child and returns its response, not yet read (stream it, then close it)."""
        if not self.ready:
            raise EngineError("Model is not ready. Ask an admin to press Download on the Updates card if weights are missing.", 503)
        if self._processor is False:
            self._processor = self._processor_of()
        if body is not None and path == "/v1/chat/completions":
            body = with_processor(body, self._processor or None)
        headers = {"Content-Type": content_type} if content_type else {}
        try:
            request = self._http.build_request("POST" if body is not None else "GET", f"{self.url}{path}", content=body, headers=headers)
            return await self._http.send(request, stream=True)
        except httpx.HTTPError as error:
            self.ready = False
            raise EngineError(f"The SGLang server is not reachable ({type(error).__name__})", 503) from None

    # Updates: the Hub revision against the one downloaded into the Hugging Face cache.

    async def cached_sha(self) -> str | None:
        return await asyncio.to_thread(self._cached_sha_of)

    async def remote_sha(self) -> str:
        return await asyncio.to_thread(self._remote_sha_of)

    async def pull(self) -> None:
        await asyncio.to_thread(self._download_of)

    async def unload(self) -> None:
        """New weights are on disk: restart the child so it loads them."""
        await self.restart()
