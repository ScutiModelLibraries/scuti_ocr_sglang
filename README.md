# scuti_ocr_sglang

An async client for an SGLang server running Baidu's [Unlimited OCR 2](https://github.com/baidu/Unlimited-OCR). **You start the server; this library sends it page images.**

> **Untested: never run against a real server.** Baidu tested an A800 with 80 GB and names no smaller card. SGLang servers run on Linux with an NVIDIA GPU.

## Install

```bash
uv add "scuti-ocr-sglang @ git+https://github.com/ScutiModelLibraries/scuti_ocr_sglang.git"
```

## Start the server

On the GPU machine, in the Python environment that will serve:

1. Fetch the weights with `await download("weights/unlimited-ocr")`. The folder also gets Baidu's SGLang wheel, under `wheel/`.
2. Install it, with the versions the old service used: `uv pip install weights/unlimited-ocr/wheel/*.whl pymupdf==1.27.2.2 fastokens==0.3.2`
3. Start it with `server_command()` and `server_env()`:

```python
import asyncio
import os

from scuti_ocr_sglang import server_command, server_env


async def serve() -> None:
    process = await asyncio.create_subprocess_exec(
        *server_command("weights/unlimited-ocr"), env={**os.environ, **server_env()}
    )
    await process.wait()


asyncio.run(serve())
```

The server listens on `127.0.0.1:10000` and takes minutes to load. `server_command` takes `python`, `port`, `mem_fraction`, `max_running` and `max_prefill_tokens`.

## Read a page

```python
import asyncio
from pathlib import Path

from scuti_ocr_sglang import SGLang


async def main() -> None:
    page = await asyncio.to_thread(Path("page.png").read_bytes)
    async with SGLang("http://127.0.0.1:10000") as ocr:
        if await ocr.ready():
            print((await ocr.recognize(page)).text)


asyncio.run(main())
```

`recognize` takes one PNG, JPEG or WebP image of at most 10 MiB and `max_tokens` (default 2048). `confidence` is always `None`. If the `sglang` package is installed where the client runs, Baidu's no-repeat processor is added to each request.

Errors: `ValueError` for a bad image or a request the server rejects, `RuntimeError` when the server is unreachable, times out or returns no text.
