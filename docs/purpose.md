# Purpose

**Kind:** image(s) → text (OCR / document parsing)

**Group:** OCR

**Tags:** `gpu`, `streaming`, `not-yet-run`

| | |
|---|---|
| Input | OpenAI-style chat request with page images as `image_url` data URLs and the Baidu parse prompt. Multi-page. |
| Output | Parsed text, streamable. |
| Runs on | NVIDIA GPU in a Linux container (Baidu Unlimited OCR 2 on SGLang). No native Windows run; Docker Desktop with WSL2 untested. Never run yet. |

**Use for:** whole-page and multi-page document OCR. Called by `ToolServices/Reader`.
**Not for:** general vision chat, native Windows, machines without a GPU.
