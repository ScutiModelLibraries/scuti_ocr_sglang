import json
import sys

import httpx
import pytest

from engine import SGLangEngine

SLEEPER = [sys.executable, "-c", "import time; time.sleep(120)"]  # stands in for the SGLang child process


@pytest.fixture(autouse=True)
def _tmp_tokens_file(tmp_path, monkeypatch):
    """Keeps tokens.json and settings.json out of the repo, and a saved setting from leaking into the next test."""
    monkeypatch.setenv("SERVICE_TOKENS_FILE", str(tmp_path / "tokens.json"))


def make_engine(up: bool = True, processor: str | None = "PROC", **options):
    """An engine whose child is a sleeping Python process and whose SGLang answers come from a fake: /health is 200, a chat call
    echoes the JSON it got as {"echo": ...}, /v1/models lists the model. `engine.requests` lists what reached the fake.
    `up=False` makes the fake refuse connections."""
    seen = []

    def reply(status: int, data: dict) -> httpx.Response:
        """A response with a real byte stream, as SGLang's is, so the service can stream it."""
        return httpx.Response(status, headers={"content-type": "application/json"}, stream=httpx.ByteStream(json.dumps(data).encode()))

    def handler(request: httpx.Request) -> httpx.Response:
        if not up:
            raise httpx.ConnectError("refused")
        if request.url.path == "/health":
            return httpx.Response(200)
        seen.append({"path": request.url.path, "body": json.loads(request.content) if request.content else None})
        if request.url.path == "/v1/models":
            return reply(200, {"data": [{"id": "Unlimited-OCR-2"}]})
        if seen[-1]["body"] and seen[-1]["body"].get("fail"):
            return reply(500, {"error": "boom"})
        return reply(200, {"echo": seen[-1]["body"]})

    options.setdefault("cached_sha", lambda: "sha")
    options.setdefault("remote_sha", lambda: "sha")
    options.setdefault("download", lambda: None)
    engine = SGLangEngine(SLEEPER, {}, "http://sglang:10000", http=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
                          processor=lambda: processor, backoff=0.05, **options)
    engine.requests = seen
    return engine
