"""Application dependency container for clean service wiring and test isolation."""

from __future__ import annotations

from dataclasses import dataclass
import logging
import time

from app.config import Settings, get_settings
from app.db.crypto import FieldCipher
from app.db.seed import seed_synthetic_data
from app.db.store import KhataStore, SqliteKhataStore
from app.db.supabase_store import SupabaseKhataStore
from app.services.gemini_engine import GeminiKhataEngine
from app.services.gnani_adapter import GnaniSpeechAdapter
from app.services.ledger_engine import LedgerEngine

logger = logging.getLogger(__name__)


@dataclass
class AppContainer:
    settings: Settings
    db: KhataStore
    cipher: FieldCipher
    ledger: LedgerEngine
    gemini: GeminiKhataEngine
    gnani: GnaniSpeechAdapter
    storage_fallback_reason: str | None = None

    def for_user(self, user: dict) -> "AppContainer":
        """Return an AppContainer bound to this authenticated user's isolated khata store."""
        uid = int(user["id"])
        lang = str(user.get("preferred_language") or "hi-IN")
        tenant_db = self.db.for_user(uid, preferred_language=lang)
        return AppContainer(
            settings=self.settings,
            db=tenant_db,
            cipher=self.cipher,
            ledger=LedgerEngine(tenant_db, self.cipher),
            gemini=self.gemini,
            gnani=self.gnani,
            storage_fallback_reason=self.storage_fallback_reason,
        )


_container: AppContainer | None = None
_supabase_retry_after: float = 0.0


def build_container(settings: Settings | None = None, db_path: str | None = None) -> AppContainer:
    global _supabase_retry_after
    cfg = settings or get_settings()
    cipher = FieldCipher(cfg.ledger_encryption_key or None)
    storage_fallback_reason: str | None = None

    if db_path is not None:
        db: KhataStore = SqliteKhataStore(db_path=db_path)
        seed_synthetic_data(db, cipher)
    elif cfg.has_supabase:
        try:
            db = SupabaseKhataStore(
                supabase_url=cfg.supabase_url,
                secret_key=cfg.supabase_secret_key,
            )
            seed_synthetic_data(db, cipher)
        except Exception as exc:
            _supabase_retry_after = time.monotonic() + 15.0
            storage_fallback_reason = (
                f"Supabase unreachable ({type(exc).__name__}: {str(exc)[:140]}). "
                "Running on local SQLite fallback."
            )
            logger.warning("%s", storage_fallback_reason)
            db = SqliteKhataStore(db_path=cfg.resolved_database_path)
            seed_synthetic_data(db, cipher)
    else:
        db = SqliteKhataStore(db_path=cfg.resolved_database_path)
        seed_synthetic_data(db, cipher)

    return AppContainer(
        settings=cfg,
        db=db,
        cipher=cipher,
        ledger=LedgerEngine(db, cipher),
        gemini=GeminiKhataEngine(cfg),
        gnani=GnaniSpeechAdapter(cfg),
        storage_fallback_reason=storage_fallback_reason,
    )


def get_container() -> AppContainer:
    global _container, _supabase_retry_after
    if _container is None:
        _container = build_container()
    elif (
        _container.storage_fallback_reason is not None
        and _container.settings.has_supabase
        and time.monotonic() >= _supabase_retry_after
    ):
        # Heal warm serverless containers after a transient Supabase failure
        try:
            sb_db = SupabaseKhataStore(
                supabase_url=_container.settings.supabase_url,
                secret_key=_container.settings.supabase_secret_key,
            )
            seed_synthetic_data(sb_db, _container.cipher)
            _container = AppContainer(
                settings=_container.settings,
                db=sb_db,
                cipher=_container.cipher,
                ledger=LedgerEngine(sb_db, _container.cipher),
                gemini=_container.gemini,
                gnani=_container.gnani,
                storage_fallback_reason=None,
            )
            _supabase_retry_after = 0.0
        except Exception:
            _supabase_retry_after = time.monotonic() + 15.0
    return _container


def set_container(container: AppContainer | None) -> None:
    global _container, _supabase_retry_after
    _container = container
    _supabase_retry_after = 0.0
