"""Voqalize self-hosted Brain adapter for SmartKhata.

Connects outbound to the Voqalize Cortex relay (wss://cortex.prod.voqalize.com/agent)
using ``voqalize-agent-sdk`` (requires Python >= 3.12) while executing every ledger
read/write deterministically through SmartKhata's existing ``LedgerEngine``.

Run locally:
    backend\\.venv-voqalize\\Scripts\\python.exe -m app.services.voqalize_brain
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv

from app.deps import AppContainer, get_container
from app.schemas.models import LanguageCode, LatencyBreakdown, VoiceTurnPlan
from app.services.fast_path import try_fast_path, verify_and_guard_plan
from app.services.responsible_ai import get_ai_disclosure

ROOT_DIR = Path(__file__).resolve().parents[3]
load_dotenv(ROOT_DIR / ".env")

_SUPPORTED_LANGUAGES: set[str] = {"hi-IN", "kn-IN", "ta-IN", "te-IN", "en-IN"}
_LANG_PREFIX_MAP: dict[str, LanguageCode] = {
    "hi": "hi-IN",
    "kn": "kn-IN",
    "ta": "ta-IN",
    "te": "te-IN",
    "en": "en-IN",
}


def normalize_voqalize_language(raw_lang: str | None, default: LanguageCode = "hi-IN") -> LanguageCode:
    """Map Voqalize BCP-47 tags (e.g. 'hi', 'en-US', 'kn-IN') to SmartKhata LanguageCode."""
    if not raw_lang:
        return default
    cleaned = raw_lang.strip()
    if cleaned in _SUPPORTED_LANGUAGES:
        return cleaned  # type: ignore[return-value]
    prefix = cleaned.split("-", 1)[0].lower()
    return _LANG_PREFIX_MAP.get(prefix, default)


def _strip_duplicate_disclosure(reply: str, language: LanguageCode) -> str:
    """Avoid repeating the AI disclosure when greet() already spoke it on session start."""
    disclosure = get_ai_disclosure(language)
    if reply.startswith(disclosure):
        return reply[len(disclosure):].lstrip()
    return reply


def run_smartkhata_turn(
    container: AppContainer,
    session_id: str,
    text: str,
    language: LanguageCode = "hi-IN",
    greeted: bool = False,
) -> str:
    """Execute one SmartKhata voice turn deterministically and return the spoken reply."""
    transcript = (text or "").strip()
    if not transcript:
        return "I didn't catch that. Please repeat the customer name and amount."

    t_fp0 = time.perf_counter()
    pending = container.ledger.get_pending_action(session_id)
    known_names = container.ledger.list_customer_names()
    ai_mode = container.db.get_setting("ai_mode", container.settings.ai_mode)
    ephemeral = container.db.get_setting("ephemeral_transcripts", "false") == "true"

    fp_candidate = try_fast_path(transcript, language, pending, known_names)
    plan: VoiceTurnPlan | None = fp_candidate
    model_used = "deterministic-fast-path"
    fast_path_ms = int((time.perf_counter() - t_fp0) * 1000)

    ai_ms = 0
    if plan is None:
        if container.settings.has_gemini and ai_mode != "offline":
            t_ai0 = time.perf_counter()
            try:
                plan, model_used = container.gemini.parse_turn(
                    language=language,
                    known_customers=known_names,
                    pending_action=pending,
                    ai_mode=ai_mode,
                    transcript=transcript,
                )
                plan = verify_and_guard_plan(plan)
            except Exception:
                plan = VoiceTurnPlan(
                    transcript=transcript,
                    intent="unknown",
                    confidence=0.3,
                    detected_language=language,
                )
                model_used = "offline-fallback"
            ai_ms = int((time.perf_counter() - t_ai0) * 1000)
        else:
            plan = VoiceTurnPlan(
                transcript=transcript,
                intent="unknown",
                confidence=0.3,
                detected_language=language,
            )
            model_used = "offline-deterministic"

    response = container.ledger.process_turn(
        session_id=session_id,
        plan=plan,
        language=language,
        model_used=f"voqalize:{model_used}",
        latency=LatencyBreakdown(fast_path_ms=fast_path_ms, ai_ms=ai_ms),
        ephemeral_transcripts=ephemeral,
        channel="voqalize_voice",
        interactive_confirm=False,
    )
    reply = response.spoken_reply
    return _strip_duplicate_disclosure(reply, language) if greeted else reply


def _build_brain_class():
    """Import voqalize.sdk lazily so Python 3.11 environments can still import helpers."""
    import logging
    from voqalize.sdk import Brain, SpeechChunk, SpeechEnd, SpeechStart

    logger = logging.getLogger("smartkhata.voqalize")

    class SmartKhataBrain(Brain):
        """Voqalize Brain wired directly to SmartKhata's deterministic LedgerEngine."""

        def __init__(self) -> None:
            self.container = get_container()
            self._session_ids: dict[int, str] = {}
            self._greeted_sessions: set[str] = set()
            self._default_lang: LanguageCode = "hi-IN"

        def _get_session_id(self, session) -> str:
            sid = getattr(session, "session_id", None) or getattr(session, "id", None)
            if sid:
                return f"voqalize-{sid}"
            key = id(session)
            if key not in self._session_ids:
                self._session_ids[key] = f"voqalize-{uuid.uuid4().hex[:12]}"
            return self._session_ids[key]

        async def on_session_start(self, session) -> None:
            sid = self._get_session_id(session)
            print(f"[VOQALIZE] session_start id={sid} init={getattr(session, 'init', None)!r}", flush=True)
            logger.info("session_start id=%s", sid)

        async def greet(self, session) -> str:
            sid = self._get_session_id(session)
            self._greeted_sessions.add(sid)
            disclosure = get_ai_disclosure(self._default_lang)
            greeting = (
                f"{disclosure} "
                "Say a customer name and udhaar or payment amount, or ask for today's total."
            )
            print(f"[VOQALIZE] greet -> {greeting!r}", flush=True)
            return greeting

        async def on_user_message(self, session, msg):
            session_id = self._get_session_id(session)
            raw_lang = getattr(msg, "language", "")
            lang = normalize_voqalize_language(raw_lang, default=self._default_lang)
            print(f"[VOQALIZE] user_msg id={session_id} lang={raw_lang!r}->{lang} text={msg.text!r}", flush=True)
            try:
                reply = await asyncio.to_thread(
                    run_smartkhata_turn,
                    self.container,
                    session_id,
                    msg.text,
                    lang,
                    session_id in self._greeted_sessions,
                )
            except Exception as exc:
                print(f"[VOQALIZE] ERROR in run_smartkhata_turn: {type(exc).__name__}: {exc}", flush=True)
                reply = "Sorry, I hit a ledger error. Please try repeating that entry."
            print(f"[VOQALIZE] reply -> {reply!r}", flush=True)
            yield SpeechStart()
            yield SpeechChunk(reply)
            yield SpeechEnd()

        async def on_finalize(self, session, fin) -> None:
            print(
                f"[VOQALIZE] finalize interrupted={getattr(fin, 'interrupted', None)} "
                f"heard={getattr(fin, 'heard', '')!r}",
                flush=True,
            )

        async def on_error(self, session, error) -> None:
            print(f"[VOQALIZE] error from Voqalize: {error!r}", flush=True)

        async def on_session_end(self, session) -> None:
            sid = self._get_session_id(session)
            print(f"[VOQALIZE] session_end id={sid}", flush=True)

    return SmartKhataBrain


async def main() -> None:
    from voqalize.sdk import configure_logging, serve

    cortex_url = os.environ.get("VOQALIZE_CORTEX_URL", "").strip()
    api_key = os.environ.get("VOQALIZE_AGENT_SECRET", "").strip()
    if not cortex_url or not api_key:
        print(
            "Missing VOQALIZE_CORTEX_URL or VOQALIZE_AGENT_SECRET in environment / .env.",
            file=sys.stderr,
        )
        sys.exit(1)

    configure_logging()
    brain_cls = _build_brain_class()
    print(f"Connecting SmartKhataBrain to {cortex_url} ...", flush=True)
    await serve(
        brain_cls,
        version="0.1.0",
        cortex_url=cortex_url,
        api_key=api_key,
    )


if __name__ == "__main__":
    asyncio.run(main())
