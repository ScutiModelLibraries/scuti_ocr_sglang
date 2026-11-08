import asyncio
import json

import pytest

from conftest import make_engine
from engine import EngineError, server_command, server_env, with_processor
from options import SETTINGS

OPTIONS = {spec.key: spec.default for spec in SETTINGS}


def test_the_command_has_the_flags_of_baidus_readme():
    command = server_command(OPTIONS, 10000)
    for flag in ("--enable-custom-logit-processor", "--enable-streaming-session", "--disable-radix-cache", "--allow-auto-truncate"):
        assert flag in command
    pairs = dict(zip(command, command[1:]))
    assert pairs["--model-path"] == "baidu/Unlimited-OCR-2" and pairs["--served-model-name"] == "Unlimited-OCR-2"
    assert pairs["--chat-template"] == "unlimited-ocr" and pairs["--mem-fraction-static"] == "0.7"
    assert pairs["--host"] == "127.0.0.1" and pairs["--port"] == "10000"


def test_settings_reach_the_flags_and_the_environment():
    options = {**OPTIONS, "mem_fraction": 0.5, "page_window": 0, "max_page_tokens": 5}
    assert dict(zip(server_command(options), server_command(options)[1:]))["--mem-fraction-static"] == "0.5"
    env = server_env(options)
    assert env["SGLANG_UOCR_EANABLE_DOC_LIMIT"] == "0" and env["SGLANG_UOCR_MAX_PAGE_TOKENS"] == "5"
    assert server_env(OPTIONS)["SGLANG_UOCR_EANABLE_DOC_LIMIT"] == "1" and server_env(OPTIONS)["SGLANG_UOCR_DOC_GUNDAM_PAGE_WINDOW"] == "10"


def test_the_processor_is_added_only_when_custom_params_come_without_one():
    added = json.loads(with_processor(b'{"custom_params": {"ngram_size": 35}}', "PROC"))
    assert added["custom_logit_processor"] == "PROC"
    for body in (b'{"messages": []}', b'{"custom_params": {"a": 1}, "custom_logit_processor": "MINE"}', b"not json", b"[1]"):
        assert with_processor(body, "PROC") == body or json.loads(with_processor(body, "PROC")).get("custom_logit_processor") == "MINE"
    assert with_processor(b'{"custom_params": {"a": 1}}', None) == b'{"custom_params": {"a": 1}}'


def test_start_runs_a_child_and_stop_ends_it():
    async def scenario():
        engine = make_engine()
        await engine.start()
        assert engine.running
        process = engine._process
        await engine.start()  # starting twice keeps the same child
        assert engine._process is process
        await engine.stop()
        assert not engine.running and not engine.ready
        await engine.close()

    asyncio.run(scenario())


def test_the_supervisor_restarts_a_child_that_died():
    async def scenario():
        engine = make_engine()
        await engine.start()
        first = engine._process
        first.kill()
        await first.wait()
        task = asyncio.create_task(engine.supervise())
        for _ in range(100):
            await asyncio.sleep(0.05)
            if engine.running and engine._process is not first:
                break
        task.cancel()
        assert engine.running and engine._process is not first
        await engine.close()

    asyncio.run(scenario())


def test_forward_refuses_until_the_child_is_ready_and_a_dead_one_is_503():
    async def scenario():
        engine = make_engine()
        with pytest.raises(EngineError) as error:
            await engine.forward("/v1/models", None, None)
        assert error.value.status == 503
        await engine.start()
        assert await engine.probe() is True
        reply = await engine.forward("/v1/chat/completions", b'{"custom_params": {"a": 1}}', "application/json")
        assert (await reply.aread()) and engine.requests[0]["body"]["custom_logit_processor"] == "PROC"
        await reply.aclose()
        await engine.close()
        dead = make_engine(up=False)
        assert await dead.probe() is False

    asyncio.run(scenario())


def test_child_always_has_hugging_face_offline_mode():
    env = server_env(OPTIONS)
    assert env["HF_HUB_OFFLINE"] == "1"
    assert env["TRANSFORMERS_OFFLINE"] == "1"


def test_missing_snapshot_never_starts_child_or_downloads(monkeypatch):
    import engine as module
    def absent(path):
        raise EngineError("Model weights are not downloaded. Ask an admin to press Download on the Updates card.", 503)
    monkeypatch.setattr(module, "local_model_path", absent)
    async def scenario():
        engine = make_engine(cached_sha=lambda: None)
        engine._command = server_command(OPTIONS)
        await engine.start()
        assert not engine.running and not engine.ready
        with pytest.raises(EngineError, match="Download") as caught:
            await engine.forward("/v1/models", None, None)
        assert caught.value.status == 503
        await engine.close()
    asyncio.run(scenario())


def test_local_model_lookup_is_cache_only(monkeypatch):
    import huggingface_hub
    import engine as module
    def cached(repo, **options):
        assert options["local_files_only"] is True
        return "downloaded-snapshot"
    monkeypatch.setattr(huggingface_hub, "snapshot_download", cached)
    assert module.local_model_path("org/missing-model") == "downloaded-snapshot"


def test_child_uses_local_snapshot_and_forces_offline_even_with_online_env(monkeypatch):
    from types import SimpleNamespace
    import engine as module
    seen = {}
    monkeypatch.setattr(module, "local_model_path", lambda path: "/downloaded/snapshot")
    async def spawn(*command, **options):
        seen.update(command=command, env=options["env"])
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    async def scenario():
        engine = make_engine()
        engine._command = server_command(OPTIONS)
        engine._env = {"HF_HUB_OFFLINE": "0", "TRANSFORMERS_OFFLINE": "0"}
        await engine.start()
        await engine.close()
    asyncio.run(scenario())
    index = seen["command"].index("--model-path") + 1
    assert seen["command"][index] == "/downloaded/snapshot"
    assert seen["env"]["HF_HUB_OFFLINE"] == seen["env"]["TRANSFORMERS_OFFLINE"] == "1"
