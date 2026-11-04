import asyncio

import pytest

from conftest import make_engine
from updates import Updates


def updates(cached="old", latest="new", downloads=None, **options):
    engine = make_engine(cached_sha=lambda: cached, remote_sha=lambda: latest,
                         download=lambda: (downloads if downloads is not None else []).append("m"), **options)
    return engine, Updates(engine.model, cached_sha=engine.cached_sha, remote_sha=engine.remote_sha,
                           download=engine.pull, unload=engine.unload)


def test_a_check_reports_a_newer_revision_without_downloading():
    downloads = []
    _, found = updates(downloads=downloads)
    status = asyncio.run(found.check())
    assert status["weights"] == [{"repo": "unlimited-ocr-2", "cached": "old", "latest": "new", "update": True}]
    assert status["error"] is None and downloads == []


def test_the_same_revision_is_not_an_update():
    _, found = updates(cached="same", latest="same")
    assert asyncio.run(found.check())["weights"][0]["update"] is False


def test_a_failed_check_is_reported_not_raised():
    def broken():
        raise OSError("offline")

    engine = make_engine(remote_sha=broken)
    status = asyncio.run(Updates(engine.model, cached_sha=engine.cached_sha, remote_sha=engine.remote_sha,
                                 download=engine.pull, unload=engine.unload).check())
    assert "offline" in status["error"]


def test_updating_downloads_then_restarts_the_child():
    async def scenario():
        downloads = []
        engine, found = updates(downloads=downloads)
        await engine.start()
        first = engine._process
        await found.update_weights()
        assert downloads == ["m"] and engine.running and engine._process is not first
        await engine.close()

    asyncio.run(scenario())


def test_a_failed_download_keeps_the_child_running():
    def broken():
        raise OSError("disk full")

    async def scenario():
        engine = make_engine(cached_sha=lambda: "old", remote_sha=lambda: "new", download=broken)
        found = Updates(engine.model, cached_sha=engine.cached_sha, remote_sha=engine.remote_sha,
                        download=engine.pull, unload=engine.unload)
        await engine.start()
        first = engine._process
        with pytest.raises(OSError):
            await found.update_weights()
        assert engine._process is first and engine.running
        await engine.close()

    asyncio.run(scenario())
