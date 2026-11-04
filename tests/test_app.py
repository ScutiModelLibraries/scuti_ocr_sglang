import json

from fastapi.testclient import TestClient

from app import create_app
from conftest import make_engine
from options import SETTINGS
from settings import Config
from tokens import TokenStore

BODY = {"model": "Unlimited-OCR-2", "messages": [{"role": "user", "content": "hi"}]}


def client(**options):
    engine = options.pop("engine", None) or make_engine()
    engine.ready = True  # the supervisor only runs inside a lifespan, which these tests do not start
    return TestClient(create_app(engine, **options)), engine


def configured(tmp_path, **values):
    config = Config(tmp_path / "settings.json", SETTINGS)
    config.set({"warm": False, "update_check_hours": 0, **values})
    return config


def test_chat_is_forwarded_and_the_answer_returned_as_is():
    api, engine = client()
    reply = api.post("/v1/chat/completions", json=BODY)
    assert reply.status_code == 200 and reply.json() == {"echo": BODY}
    assert engine.requests == [{"path": "/v1/chat/completions", "body": BODY}]


def test_the_processor_is_added_for_custom_params():
    api, engine = client()
    api.post("/v1/chat/completions", json={**BODY, "custom_params": {"ngram_size": 35}})
    assert engine.requests[0]["body"]["custom_logit_processor"] == "PROC"


def test_an_upstream_error_status_passes_through():
    api, _ = client()
    assert api.post("/v1/chat/completions", json={**BODY, "fail": True}).status_code == 500


def test_models_are_listed():
    api, _ = client()
    assert api.get("/v1/models").json() == {"data": [{"id": "Unlimited-OCR-2"}]}


def test_a_child_that_is_not_ready_gives_503():
    engine = make_engine()
    api = TestClient(create_app(engine))
    assert api.post("/v1/chat/completions", json=BODY).status_code == 503
    assert api.get("/health").json()["ready"] is False  # nothing runs here, so the probe fails


def test_health_is_ready_when_the_child_answers():
    api, engine = client()
    engine._process = type("Alive", (), {"returncode": None})()  # `running` needs a live child for the probe to count
    assert api.get("/health").json() == {"status": "ok", "model": "unlimited-ocr-2", "ready": True, "num_thread": None}


def test_the_request_size_limit_applies(tmp_path):
    api, engine = client(config=configured(tmp_path, max_body_mb=1))
    assert api.post("/v1/chat/completions", content=b"x" * (1024 * 1024 + 1)).status_code == 413
    assert not engine.requests


def test_with_an_admin_password_calls_need_a_token(tmp_path):
    store = TokenStore(tmp_path / "t.json")
    api, _ = client(admin_password="pw", tokens=store)
    admin = {"X-Internal-Token": "pw"}
    assert api.post("/v1/chat/completions", json=BODY).status_code == 401
    narrow = api.post("/admin/tokens", json={"name": "a", "projects": ["other"]}, headers=admin).json()["token"]
    assert api.post("/v1/chat/completions", json=BODY, headers={"X-Internal-Token": narrow}).status_code == 403
    wide = api.post("/admin/tokens", json={"name": "b"}, headers=admin).json()["token"]
    assert api.post("/v1/chat/completions", json=BODY, headers={"X-Internal-Token": wide}).status_code == 200
    assert api.get("/health").status_code == 200
    assert api.post("/admin/restart").status_code == 401


def test_metrics_need_the_admin_password():
    api, _ = client(admin_password="pw")
    assert api.get("/metrics").status_code == 401
    assert "sglm_request_seconds" in api.get("/metrics", headers={"X-Internal-Token": "pw"}).text


def test_restart_starts_the_child():
    engine = make_engine()
    with TestClient(create_app(engine, admin_password="pw")) as api:  # leaving the block stops the child
        assert api.post("/admin/restart", headers={"X-Internal-Token": "pw"}).json() == {"restarted": True}
        assert engine.running
    assert not engine.running


def test_workers_report_one_replica():
    api, _ = client(admin_password="pw", max_inflight=7)
    assert api.get("/admin/workers", headers={"X-Internal-Token": "pw"}).json() == {"replicas": 1, "parallel": 7}


def test_json_bodies_survive_the_round_trip():
    api, engine = client()
    api.post("/v1/chat/completions", content=json.dumps({"a": "é", "n": 1}).encode(), headers={"Content-Type": "application/json"})
    assert engine.requests[0]["body"] == {"a": "é", "n": 1}
