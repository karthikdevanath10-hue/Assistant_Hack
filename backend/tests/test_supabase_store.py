"""Unit tests for SupabaseKhataStore selection, URL normalization, and fallback."""

from __future__ import annotations

from app import deps as deps_mod
from app.config import Settings
from app.db.supabase_store import _clean_base_url


def test_clean_base_url_strips_rest_suffix():
    assert _clean_base_url("https://abc.supabase.co/rest/v1/") == "https://abc.supabase.co"
    assert _clean_base_url("https://abc.supabase.co/rest/v1") == "https://abc.supabase.co"
    assert _clean_base_url("https://abc.supabase.co/") == "https://abc.supabase.co"


def test_build_container_selects_supabase_when_configured(monkeypatch):
    class _FakeSupabase:
        backend_name = "supabase"
        database_label = "supabase:default"

        def __init__(self, supabase_url="", secret_key=""):
            assert supabase_url == "https://demo.supabase.co"
            assert secret_key == "sb_secret_demo"

        def unit_of_work(self):
            from contextlib import nullcontext
            return nullcontext()

        def count_customers(self):
            return 1

    monkeypatch.setattr(deps_mod, "SupabaseKhataStore", _FakeSupabase)
    settings = Settings(
        gemini_api_key="",
        gnani_api_key="",
        supabase_url="https://demo.supabase.co",
        supabase_secret_key="sb_secret_demo",
        ledger_encryption_key="sb-test-key",
    )
    container = deps_mod.build_container(settings=settings)
    assert container.db.backend_name == "supabase"
    assert container.storage_fallback_reason is None


def test_build_container_falls_back_to_sqlite_when_supabase_fails(tmp_path, monkeypatch):
    def _boom(supabase_url="", secret_key=""):
        raise RuntimeError("Network unreachable")

    monkeypatch.setattr(deps_mod, "SupabaseKhataStore", _boom)
    settings = Settings(
        gemini_api_key="",
        gnani_api_key="",
        supabase_url="https://demo.supabase.co",
        supabase_secret_key="sb_secret_demo",
        database_path=str(tmp_path / "sb_fallback.db"),
        ledger_encryption_key="sb-fallback-key",
    )
    container = deps_mod.build_container(settings=settings)
    assert container.db.backend_name == "sqlite"
    assert container.storage_fallback_reason is not None
    assert "Supabase unreachable" in container.storage_fallback_reason
