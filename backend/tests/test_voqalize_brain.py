"""Unit tests for SmartKhata's Voqalize Brain adapter helpers."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.deps import build_container, set_container
from app.main import app
from app.services.voqalize_brain import normalize_voqalize_language, run_smartkhata_turn


def test_normalize_voqalize_language_maps_bcp47_tags():
    assert normalize_voqalize_language("hi") == "hi-IN"
    assert normalize_voqalize_language("en-US") == "en-IN"
    assert normalize_voqalize_language("kn-IN") == "kn-IN"
    assert normalize_voqalize_language("ta") == "ta-IN"
    assert normalize_voqalize_language("te") == "te-IN"
    assert normalize_voqalize_language("") == "hi-IN"
    assert normalize_voqalize_language("fr-FR") == "hi-IN"


def test_run_smartkhata_turn_commits_udhaar_deterministically(tmp_path):
    db_file = str(tmp_path / "voqalize_test.db")
    cfg = Settings(gemini_api_key="", mongodb_url="", database_path=db_file)
    container = build_container(settings=cfg, db_path=db_file)

    reply = run_smartkhata_turn(
        container,
        session_id="voqalize-test-1",
        text="Suresh ka 340 udhaar",
        language="hi-IN",
    )
    assert "340" in reply
    assert "Suresh" in reply

    query_reply = run_smartkhata_turn(
        container,
        session_id="voqalize-test-1",
        text="Aaj kitna udhaar gaya?",
        language="hi-IN",
    )
    assert "340" in query_reply


def test_voqalize_status_and_unconfigured_start_guard(tmp_path):
    db_file = str(tmp_path / "voqalize_api.db")
    cfg = Settings(
        gemini_api_key="",
        mongodb_url="",
        voqalize_agent_secret="",
        voqalize_agent_id="",
        database_path=db_file,
    )
    set_container(build_container(settings=cfg, db_path=db_file))
    client = TestClient(app)

    status = client.get("/api/voice/voqalize/status")
    assert status.status_code == 200
    assert status.json()["configured"] is False

    start = client.post("/api/voice/voqalize/start")
    assert start.status_code == 503
