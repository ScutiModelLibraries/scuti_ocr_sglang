"""Client for Baidu's SGLang Unlimited OCR 2 server.

The user starts the SGLang server themselves; this library only talks to it.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any

import httpx

from .server import SERVED_NAME, ngram_processor

_DEFAULT_URL = "http://127.0.0.1:10000"
_CONNECT_TIMEOUT = 5.0
_READ_TIMEOUT = 280.0
_MAX_IMAGE_BYTES = 10 * 1024 * 1024

# Baidu's parse prompt, copied from the LocalRouter sglang worker (_chat_body, PARSE_PROMPT).
PARSE_PROMPT = "<PAGE><image>Multi page parsing."


@dataclass(frozen=True)
class OcrResult:
    text: str
    confidence: float | None = None


class SGLang:
    """Async client for one SGLang server running Unlimited OCR 2.

    The user starts the server; this library does not start or supervise it.
    Use as an async context manager or call :meth:`aclose` when done; a client
    passed in is never closed by this class.
    """

    def __init__(self, url: str = _DEFAULT_URL, *, client: httpx.AsyncClient | None = None) -> None:
        self._url = url.rstrip("/")
        self._owns_client = client is None
        self._client = client or httpx.AsyncClient()

    async def __aenter__(self) -> "SGLang":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        """Close the client this instance created (if any)."""
        if self._owns_client:
            await self._client.aclose()

    async def ready(self) -> bool:
        """True when GET {url}/health returns 200; False when unreachable."""
        try:
            response = await self._client.get(
                f"{self._url}/health", timeout=httpx.Timeout(10.0, connect=_CONNECT_TIMEOUT),
            )
        except httpx.HTTPError:
            return False
        return response.status_code == 200

    async def recognize(self, image: bytes, *, max_tokens: int = 2048) -> OcrResult:
        """Run OCR on one PNG, JPEG or WebP image of at most 10 MiB."""
        media = _image_media_type(image)
        if media is None:
            raise ValueError("Send a valid PNG, JPEG or WebP image")
        if len(image) > _MAX_IMAGE_BYTES:
            raise ValueError("Image is larger than 10 MiB")
        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens < 1:
            raise ValueError("max_tokens must be an int >= 1")

        body = _chat_body(image, media, max_tokens)
        processor = ngram_processor()
        if processor:
            body["custom_logit_processor"] = processor

        try:
            response = await self._client.post(
                f"{self._url}/v1/chat/completions",
                json=body,
                timeout=httpx.Timeout(_READ_TIMEOUT, connect=_CONNECT_TIMEOUT),
            )
        except httpx.TimeoutException as error:
            raise RuntimeError("The SGLang server timed out") from error
        except httpx.HTTPError as error:
            raise RuntimeError("The SGLang server is not reachable") from error

        status = response.status_code
        if status == 200:
            try:
                piece = response.json()
                text = piece["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
                raise RuntimeError("The SGLang server answered without a parsed text") from error
            if not isinstance(text, str):
                raise RuntimeError("The SGLang server answered without a parsed text")
            return OcrResult(text=text, confidence=None)
        if status in (400, 413, 422):
            raise ValueError(f"The SGLang server rejected the request ({status})")
        raise RuntimeError(f"The SGLang server answered with {status}")


def _chat_body(image: bytes, media: str, max_tokens: int) -> dict[str, Any]:
    """The OpenAI-style chat body the LocalRouter sglang worker sends, with the image as a data: URL."""
    return {
        "model": SERVED_NAME,
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{media};base64,{base64.b64encode(image).decode('ascii')}"},
                    },
                    {"type": "text", "text": PARSE_PROMPT},
                ],
            }
        ],
        "temperature": 0,
        "skip_special_tokens": False,
        "images_config": {"crop_mode": True},
        "custom_params": {
            "ngram_size": 35,
            "window_size": 128,
            "page_token_id": 128827,
            "eos_token_id": 1,
            "max_page_tokens": 20000,
        },
        "max_tokens": max_tokens,
    }


def _image_media_type(data: bytes) -> str | None:
    """The media type for the data: URL, sniffed from the leading bytes."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) > 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None
