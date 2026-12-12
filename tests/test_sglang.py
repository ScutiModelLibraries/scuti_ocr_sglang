import asyncio
import json

import httpx
import pytest

from scuti_ocr_sglang import SGLang, server_command, server_env

PNG = b"\x89PNG\r\n\x1a\nrest"


def test_recognize_sends_baidu_body_and_maps_errors():
    seen = []
    replies = [
        httpx.Response(200, json={"choices": [{"message": {"content": "page"}}]}),
        httpx.Response(400, text="secret detail"),
        httpx.Response(500),
        httpx.Response(200, json={"choices": []}),
    ]

    def handler(request):
        if request.url.path == "/health":
            return httpx.Response(200)
        seen.append(json.loads(request.content))
        return replies.pop(0)

    async def go():
        client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        async with SGLang(client=client) as server:
            assert await server.ready()
            assert (await server.recognize(PNG)).text == "page"
            image, text = seen[0]["messages"][0]["content"]
            assert image["image_url"]["url"].startswith("data:image/png;base64,")
            assert text["text"] == "<PAGE><image>Multi page parsing."
            with pytest.raises(ValueError) as error:
                await server.recognize(PNG)
            assert "secret" not in str(error.value)
            for _ in range(2):
                with pytest.raises(RuntimeError):
                    await server.recognize(PNG)
            for bad in (b"GIF89a", PNG + b"x" * (10 * 1024 * 1024)):
                with pytest.raises(ValueError):
                    await server.recognize(bad)
        assert not client.is_closed
        await client.aclose()

    asyncio.run(go())


def test_server_command_and_env():
    command = server_command("m", python="py", port=1)
    assert command[:3] == ["py", "-m", "sglang.launch_server"] and command[-4:] == ["--host", "127.0.0.1", "--port", "1"]
    env = server_env(page_window=0)
    assert env["SGLANG_UOCR_EANABLE_DOC_LIMIT"] == "0" and env["SGLANG_UOCR_DOC_BASE_PAGE_WINDOW"] == "10"
