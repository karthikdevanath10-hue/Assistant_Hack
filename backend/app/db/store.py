"""KhataStore protocol and SQLite persistence store (cloud storage uses SupabaseKhataStore)."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sqlite3
import threading
from typing import Any, Iterator, Protocol


from app.db.database import Database


def normalize_name(name: str) -> str:
    """Normalize customer names for reliable case-insensitive fuzzy lookup."""
    return " ".join(name.strip().lower().split())


def normalize_email(email: str) -> str:
    """Normalize user email addresses for case-insensitive account lookup."""
    return email.strip().lower() if email else ""


def normalize_phone(phone: str) -> str:
    """Normalize Indian phone numbers to standard 10-digit format for account lookup."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits or (phone or "").strip()


def default_tenant_settings(preferred_language: str = "hi-IN") -> list[tuple[str, str]]:
    """Initial per-account settings stored inside each isolated khata database."""
    return [
        ("preferred_language", preferred_language or "hi-IN"),
        ("ai_mode", "cascaded"),
        ("speech_provider", "auto"),
        ("ephemeral_transcripts", "false"),
        ("dpdp_consent_accepted", "false"),
    ]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def group_transactions_by_customer(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate confirmed transaction rows by customer, sorted highest amount first."""
    buckets: dict[int, dict[str, Any]] = {}
    for row in rows:
        cid = int(row["customer_id"])
        amt = float(row["amount"])
        entry = buckets.get(cid)
        if entry is None:
            buckets[cid] = {
                "customer_id": cid,
                "customer_name": str(row.get("customer_name") or f"Customer #{cid}"),
                "amount": amt,
                "tx_count": 1,
            }
        else:
            entry["amount"] += amt
            entry["tx_count"] += 1
    out = []
    for entry in buckets.values():
        entry["amount"] = round(float(entry["amount"]), 2)
        out.append(entry)
    out.sort(key=lambda item: (-item["amount"], item["customer_name"].lower()))
    return out


class KhataStore(Protocol):
    """Repository interface implemented identically by Supabase and SQLite stores."""

    backend_name: str
    database_label: str

    @contextmanager
    def unit_of_work(self) -> Iterator[None]: ...
    def count_customers(self) -> int: ...
    def list_customers_raw(self) -> list[dict]: ...
    def list_customer_names(self) -> list[str]: ...
    def list_customers_with_totals(self, search_query: str = "") -> list[dict]: ...
    def get_customer_by_id(self, customer_id: int) -> dict | None: ...
    def get_customer_with_totals(self, customer_id: int) -> dict | None: ...
    def create_customer(
        self,
        *,
        name: str,
        phone_enc: str | None,
        reminder_opt_in: bool,
        preferred_language: str,
        is_synthetic: bool = False,
        created_at: str | None = None,
    ) -> dict: ...
    def update_customer(
        self,
        customer_id: int,
        *,
        name: str,
        phone_enc: str | None,
        reminder_opt_in: bool,
        preferred_language: str,
    ) -> dict | None: ...
    def delete_customer(self, customer_id: int) -> bool: ...
    def get_customer_balance(self, customer_id: int) -> float: ...
    def get_dashboard_summary(self, today_str: str, recent_limit: int = 12) -> dict: ...
    def list_customer_transactions(self, customer_id: int) -> list[dict]: ...
    def list_all_transactions(self) -> list[dict]: ...
    def get_customer_recent_confirmed_transactions(self, customer_id: int, limit: int = 3) -> list[dict]: ...
    def list_date_transactions(self, tx_type: str | None, target_date: str) -> list[dict]: ...

    def get_date_tx_sum(self, tx_type: str, target_date: str) -> float: ...
    def get_total_outstanding(self) -> float: ...
    def get_top_debtor(self) -> tuple[str, float] | None: ...
    def get_transaction_with_customer(self, tx_id: int) -> dict | None: ...
    def create_transaction(
        self,
        *,
        customer_id: int,
        customer_name: str,
        amount: float,
        tx_type: str,
        transaction_date: str,
        status: str = "confirmed",
        source_session_id: str | None = None,
        raw_utterance_enc: str | None = None,
        note: str | None = None,
        confidence: float = 1.0,
        audit_action: str = "create",
        audit_reason: str = "manual_entry",
        audit_new_value: dict[str, Any] | None = None,
        created_at: str | None = None,
    ) -> dict: ...
    def correct_transaction(
        self,
        tx_id: int,
        *,
        new_amount: float,
        new_tx_type: str,
        old_amount: float,
        old_tx_type: str,
        reason: str,
        updated_at: str,
    ) -> None: ...
    def export_transactions(self, customer_id: int | None = None) -> list[dict]: ...
    def list_audit_logs(self, limit: int = 50) -> list[dict]: ...
    def get_or_create_session(self, session_id: str, language: str) -> dict: ...
    def get_pending_action(self, session_id: str) -> dict | None: ...
    def update_session(
        self,
        session_id: str,
        *,
        language: str,
        pending_action: dict | None,
        last_committed_tx_ids: list[int],
        updated_at: str,
    ) -> None: ...
    def insert_voice_log(
        self,
        *,
        session_id: str,
        channel: str,
        utterance_enc: str | None,
        parsed_json: str,
        ai_reply_enc: str | None,
        model_used: str,
        latency_ms: int,
        created_at: str,
    ) -> int: ...
    def update_voice_log_latency(self, voice_log_id: int, total_ms: int) -> None: ...
    def list_voice_history(self, limit: int = 40) -> list[dict]: ...
    def ensure_default_settings(self, defaults: list[tuple[str, str]]) -> None: ...
    def get_all_settings(self) -> dict[str, str]: ...
    def get_setting(self, key: str, default: str) -> str: ...
    def upsert_settings(self, updates: dict[str, str]) -> dict[str, str]: ...
    def wipe_demo_transcripts(self) -> int: ...
    def get_user_by_email(self, email: str | None) -> dict | None: ...
    def get_user_by_phone(self, phone: str | None) -> dict | None: ...
    def get_user_by_identifier(self, identifier: str | None) -> dict | None: ...
    def get_user_by_id(self, user_id: int) -> dict | None: ...
    def create_user(
        self,
        *,
        name: str,
        shop_name: str,
        phone: str,
        email: str | None = None,
        phone_enc: str | None = None,
        password_hash: str,
        preferred_language: str = "hi-IN",
        created_at: str | None = None,
    ) -> dict: ...
    def update_user_last_login(self, user_id: int, last_login_at: str) -> None: ...
    def update_user_profile(
        self,
        user_id: int,
        *,
        name: str | None = None,
        shop_name: str | None = None,
        phone: str | None = None,
        email: str | None = None,
        preferred_language: str | None = None,
        password_hash: str | None = None,
    ) -> dict | None: ...
    def for_user(self, user_id: int, preferred_language: str = "hi-IN") -> "KhataStore": ...


class SqliteKhataStore:
    """SQLite-backed store with thread-local unit-of-work and per-user DB isolation."""

    backend_name = "sqlite"

    def __init__(self, db_path: str | Path | None = None, *, is_tenant: bool = False) -> None:
        self.db = Database(db_path=db_path)
        self.db_path = self.db.db_path
        self.database_label = self.db.db_path.name
        self._is_tenant = is_tenant
        self._local = threading.local()
        self._tenant_lock = threading.Lock()
        self._tenant_stores: dict[int, "SqliteKhataStore"] = {}

    def connect(self) -> sqlite3.Connection:
        """Legacy helper for SQLite-specific diagnostic tests."""
        return self.db.connect()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Legacy context manager for SQLite-specific diagnostic tests."""
        with self.db.transaction() as conn:
            yield conn

    @contextmanager
    def unit_of_work(self) -> Iterator[None]:
        existing = getattr(self._local, "conn", None)
        if existing is not None:
            yield
            return
        with self.db.transaction() as conn:
            self._local.conn = conn
            try:
                yield
            finally:
                self._local.conn = None

    @contextmanager
    def _conn(self, write: bool = False) -> Iterator[sqlite3.Connection]:
        active = getattr(self._local, "conn", None)
        if active is not None:
            yield active
            return
        if write:
            with self.db.transaction() as conn:
                yield conn
        else:
            with self.db.connect() as conn:
                yield conn

    def count_customers(self) -> int:
        with self._conn() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0])

    def list_customers_raw(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM customers ORDER BY name ASC").fetchall()
            return [dict(r) for r in rows]

    def list_customer_names(self) -> list[str]:
        with self._conn() as conn:
            rows = conn.execute("SELECT name FROM customers ORDER BY name ASC").fetchall()
            return [r["name"] for r in rows]

    def list_customers_with_totals(self, search_query: str = "") -> list[dict]:
        query = """
            SELECT c.*,
                COALESCE(SUM(CASE WHEN t.tx_type='credit' AND t.status='confirmed' THEN t.amount ELSE 0 END), 0) AS total_credit,
                COALESCE(SUM(CASE WHEN t.tx_type='payment' AND t.status='confirmed' THEN t.amount ELSE 0 END), 0) AS total_payment
            FROM customers c
            LEFT JOIN transactions t ON t.customer_id = c.id
        """
        params: tuple = ()
        if search_query.strip():
            query += " WHERE c.normalized_name LIKE ?"
            params = (f"%{normalize_name(search_query)}%",)
        query += " GROUP BY c.id ORDER BY c.name ASC"
        with self._conn() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def get_customer_by_id(self, customer_id: int) -> dict | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
            return dict(row) if row else None

    def get_customer_with_totals(self, customer_id: int) -> dict | None:
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT c.*,
                    COALESCE(SUM(CASE WHEN t.tx_type='credit' AND t.status='confirmed' THEN t.amount ELSE 0 END), 0) AS total_credit,
                    COALESCE(SUM(CASE WHEN t.tx_type='payment' AND t.status='confirmed' THEN t.amount ELSE 0 END), 0) AS total_payment
                FROM customers c
                LEFT JOIN transactions t ON t.customer_id = c.id
                WHERE c.id = ?
                GROUP BY c.id
                """,
                (customer_id,),
            ).fetchone()
            return dict(row) if row else None

    def create_customer(
        self,
        *,
        name: str,
        phone_enc: str | None,
        reminder_opt_in: bool,
        preferred_language: str,
        is_synthetic: bool = False,
        created_at: str | None = None,
    ) -> dict:
        now = created_at or _utc_now_iso()
        clean_name = name.strip()
        with self._conn(write=True) as conn:
            cur = conn.execute(
                """
                INSERT INTO customers
                    (name, normalized_name, phone_enc, reminder_opt_in, preferred_language, is_synthetic, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_name,
                    normalize_name(clean_name),
                    phone_enc,
                    1 if reminder_opt_in else 0,
                    preferred_language,
                    1 if is_synthetic else 0,
                    now,
                ),
            )
            cid = int(cur.lastrowid)
            row = dict(conn.execute("SELECT * FROM customers WHERE id = ?", (cid,)).fetchone())
        row["total_credit"] = 0.0
        row["total_payment"] = 0.0
        return row

    def update_customer(
        self,
        customer_id: int,
        *,
        name: str,
        phone_enc: str | None,
        reminder_opt_in: bool,
        preferred_language: str,
    ) -> dict | None:
        with self._conn(write=True) as conn:
            existing = conn.execute("SELECT id FROM customers WHERE id = ?", (customer_id,)).fetchone()
            if not existing:
                return None
            clean_name = name.strip()
            conn.execute(
                """
                UPDATE customers
                SET name = ?, normalized_name = ?, phone_enc = ?, reminder_opt_in = ?, preferred_language = ?
                WHERE id = ?
                """,
                (
                    clean_name,
                    normalize_name(clean_name),
                    phone_enc,
                    1 if reminder_opt_in else 0,
                    preferred_language,
                    customer_id,
                ),
            )
            row = conn.execute(
                """
                SELECT c.*,
                    COALESCE(SUM(CASE WHEN t.tx_type='credit' AND t.status='confirmed' THEN t.amount ELSE 0 END), 0) AS total_credit,
                    COALESCE(SUM(CASE WHEN t.tx_type='payment' AND t.status='confirmed' THEN t.amount ELSE 0 END), 0) AS total_payment
                FROM customers c
                LEFT JOIN transactions t ON t.customer_id = c.id
                WHERE c.id = ?
                GROUP BY c.id
                """,
                (customer_id,),
            ).fetchone()
            return dict(row) if row else None

    def delete_customer(self, customer_id: int) -> bool:
        with self._conn(write=True) as conn:
            existing = conn.execute("SELECT id, name FROM customers WHERE id = ?", (customer_id,)).fetchone()
            if not existing:
                return False
            conn.execute("DELETE FROM transactions WHERE customer_id = ?", (customer_id,))
            conn.execute("DELETE FROM customers WHERE id = ?", (customer_id,))
            return True

    def get_customer_balance(self, customer_id: int) -> float:
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN tx_type = 'credit' AND status = 'confirmed' THEN amount ELSE 0 END), 0) AS total_credit,
                    COALESCE(SUM(CASE WHEN tx_type = 'payment' AND status = 'confirmed' THEN amount ELSE 0 END), 0) AS total_payment
                FROM transactions
                WHERE customer_id = ?
                """,
                (customer_id,),
            ).fetchone()
            return round(float(row["total_credit"]) - float(row["total_payment"]), 2)

    def get_dashboard_summary(self, today_str: str, recent_limit: int = 12) -> dict:
        with self._conn() as conn:
            totals = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN tx_type='credit' AND status='confirmed' AND transaction_date=? THEN amount ELSE 0 END), 0) AS today_credit,
                    COALESCE(SUM(CASE WHEN tx_type='payment' AND status='confirmed' AND transaction_date=? THEN amount ELSE 0 END), 0) AS today_payment,
                    COALESCE(SUM(CASE WHEN tx_type='credit' AND status='confirmed' THEN amount ELSE 0 END), 0)
                    - COALESCE(SUM(CASE WHEN tx_type='payment' AND status='confirmed' THEN amount ELSE 0 END), 0) AS total_outstanding
                FROM transactions
                """,
                (today_str, today_str),
            ).fetchone()
            cust_count = int(conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0])
            recent_rows = conn.execute(
                """
                SELECT t.*, c.name AS customer_name
                FROM transactions t
                JOIN customers c ON c.id = t.customer_id
                WHERE t.status = 'confirmed'
                ORDER BY t.id DESC
                LIMIT ?
                """,
                (recent_limit,),
            ).fetchall()
            today_credit_rows = conn.execute(
                """
                SELECT t.customer_id, c.name AS customer_name, t.amount
                FROM transactions t
                JOIN customers c ON c.id = t.customer_id
                WHERE t.status = 'confirmed' AND t.tx_type = 'credit' AND t.transaction_date = ?
                ORDER BY t.id DESC
                """,
                (today_str,),
            ).fetchall()
            today_payment_rows = conn.execute(
                """
                SELECT t.customer_id, c.name AS customer_name, t.amount
                FROM transactions t
                JOIN customers c ON c.id = t.customer_id
                WHERE t.status = 'confirmed' AND t.tx_type = 'payment' AND t.transaction_date = ?
                ORDER BY t.id DESC
                """,
                (today_str,),
            ).fetchall()
            debtor_rows = conn.execute(
                """
                SELECT c.id AS customer_id, c.name AS customer_name,
                    ROUND(
                        COALESCE(SUM(CASE WHEN t.tx_type='credit' AND t.status='confirmed' THEN t.amount ELSE 0 END), 0)
                        - COALESCE(SUM(CASE WHEN t.tx_type='payment' AND t.status='confirmed' THEN t.amount ELSE 0 END), 0),
                        2
                    ) AS amount
                FROM customers c
                LEFT JOIN transactions t ON t.customer_id = c.id
                GROUP BY c.id
                HAVING amount > 0
                ORDER BY amount DESC, c.name ASC
                """
            ).fetchall()
        return {
            "today_credit": round(float(totals["today_credit"]), 2),
            "today_payment": round(float(totals["today_payment"]), 2),
            "total_outstanding": round(float(totals["total_outstanding"]), 2),
            "total_customers": cust_count,
            "recent_transactions": [dict(r) for r in recent_rows],
            "today_credit_customers": group_transactions_by_customer([dict(r) for r in today_credit_rows]),
            "today_payment_customers": group_transactions_by_customer([dict(r) for r in today_payment_rows]),
            "outstanding_customers": [
                {
                    "customer_id": int(r["customer_id"]),
                    "customer_name": r["customer_name"],
                    "amount": float(r["amount"]),
                    "tx_count": 1,
                }
                for r in debtor_rows
            ],
        }

    def list_customer_transactions(self, customer_id: int) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT t.*, c.name AS customer_name
                FROM transactions t
                JOIN customers c ON c.id = t.customer_id
                WHERE t.customer_id = ? AND t.status != 'voided'
                ORDER BY t.transaction_date DESC, t.id DESC
                """,
                (customer_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_all_transactions(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT t.*, c.name AS customer_name
                FROM transactions t
                JOIN customers c ON c.id = t.customer_id
                WHERE t.status != 'voided'
                ORDER BY t.transaction_date DESC, t.id DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def get_customer_recent_confirmed_transactions(self, customer_id: int, limit: int = 3) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT amount, tx_type, transaction_date
                FROM transactions
                WHERE customer_id = ? AND status = 'confirmed'
                ORDER BY transaction_date DESC, id DESC
                LIMIT ?
                """,
                (customer_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def list_date_transactions(self, tx_type: str | None, target_date: str) -> list[dict]:
        with self._conn() as conn:
            if tx_type in ("credit", "payment"):
                rows = conn.execute(
                    """
                    SELECT t.*, c.name AS customer_name
                    FROM transactions t
                    JOIN customers c ON c.id = t.customer_id
                    WHERE t.status = 'confirmed' AND t.tx_type = ? AND t.transaction_date = ?
                    ORDER BY t.id DESC
                    """,
                    (tx_type, target_date),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT t.*, c.name AS customer_name
                    FROM transactions t
                    JOIN customers c ON c.id = t.customer_id
                    WHERE t.status = 'confirmed' AND t.transaction_date = ?
                    ORDER BY t.id DESC
                    """,
                    (target_date,),
                ).fetchall()
            return [dict(r) for r in rows]

    def get_date_tx_sum(self, tx_type: str, target_date: str) -> float:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE tx_type = ? AND status = 'confirmed' AND transaction_date = ?",
                (tx_type, target_date),
            ).fetchone()
            return float(row[0])

    def get_total_outstanding(self) -> float:
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN tx_type = 'credit' AND status = 'confirmed' THEN amount ELSE 0 END), 0)
                    - COALESCE(SUM(CASE WHEN tx_type = 'payment' AND status = 'confirmed' THEN amount ELSE 0 END), 0)
                FROM transactions
                """
            ).fetchone()
            return round(float(row[0]), 2)

    def get_top_debtor(self) -> tuple[str, float] | None:
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT c.name,
                    COALESCE(SUM(CASE WHEN t.tx_type = 'credit' AND t.status = 'confirmed' THEN t.amount ELSE 0 END), 0)
                    - COALESCE(SUM(CASE WHEN t.tx_type = 'payment' AND t.status = 'confirmed' THEN t.amount ELSE 0 END), 0) AS bal
                FROM customers c
                LEFT JOIN transactions t ON t.customer_id = c.id
                GROUP BY c.id
                ORDER BY bal DESC
                LIMIT 1
                """
            ).fetchone()
            if not row:
                return None
            return row["name"], float(row["bal"])

    def get_transaction_with_customer(self, tx_id: int) -> dict | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT t.*, c.name AS customer_name FROM transactions t JOIN customers c ON c.id = t.customer_id WHERE t.id = ?",
                (tx_id,),
            ).fetchone()
            return dict(row) if row else None

    def create_transaction(
        self,
        *,
        customer_id: int,
        customer_name: str,
        amount: float,
        tx_type: str,
        transaction_date: str,
        status: str = "confirmed",
        source_session_id: str | None = None,
        raw_utterance_enc: str | None = None,
        note: str | None = None,
        confidence: float = 1.0,
        audit_action: str = "create",
        audit_reason: str = "manual_entry",
        audit_new_value: dict[str, Any] | None = None,
        created_at: str | None = None,
    ) -> dict:
        now = created_at or _utc_now_iso()
        rounded = round(float(amount), 2)
        audit_payload = audit_new_value or {
            "customer_id": customer_id,
            "amount": rounded,
            "tx_type": tx_type,
            "date": transaction_date,
        }
        with self._conn(write=True) as conn:
            cur = conn.execute(
                """
                INSERT INTO transactions
                    (customer_id, amount, tx_type, transaction_date, status, source_session_id,
                     raw_utterance_enc, note, confidence, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    customer_id,
                    rounded,
                    tx_type,
                    transaction_date,
                    status,
                    source_session_id,
                    raw_utterance_enc,
                    note,
                    confidence,
                    now,
                    now,
                ),
            )
            tx_id = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO audit_logs (transaction_id, action, old_value_json, new_value_json, reason, created_at)
                VALUES (?, ?, NULL, ?, ?, ?)
                """,
                (tx_id, audit_action, json.dumps(audit_payload), audit_reason, now),
            )
        return {
            "id": tx_id,
            "customer_id": customer_id,
            "customer_name": customer_name,
            "amount": rounded,
            "tx_type": tx_type,
            "transaction_date": transaction_date,
            "status": status,
            "note": note,
            "confidence": float(confidence),
            "created_at": now,
        }

    def correct_transaction(
        self,
        tx_id: int,
        *,
        new_amount: float,
        new_tx_type: str,
        old_amount: float,
        old_tx_type: str,
        reason: str,
        updated_at: str,
    ) -> None:
        with self._conn(write=True) as conn:
            conn.execute(
                "UPDATE transactions SET amount = ?, tx_type = ?, updated_at = ? WHERE id = ?",
                (round(new_amount, 2), new_tx_type, updated_at, tx_id),
            )
            conn.execute(
                """
                INSERT INTO audit_logs (transaction_id, action, old_value_json, new_value_json, reason, created_at)
                VALUES (?, 'correct', ?, ?, ?, ?)
                """,
                (
                    tx_id,
                    json.dumps({"amount": old_amount, "tx_type": old_tx_type}),
                    json.dumps({"amount": new_amount, "tx_type": new_tx_type}),
                    reason,
                    updated_at,
                ),
            )

    def export_transactions(self, customer_id: int | None = None) -> list[dict]:
        query = """
            SELECT t.id, c.name AS customer_name, t.transaction_date, t.tx_type, t.amount, t.status, t.note, t.created_at
            FROM transactions t
            JOIN customers c ON c.id = t.customer_id
        """
        params: tuple = ()
        if customer_id is not None:
            query += " WHERE t.customer_id = ?"
            params = (customer_id,)
        query += " ORDER BY t.transaction_date DESC, t.id DESC"
        with self._conn() as conn:
            return [dict(r) for r in conn.execute(query, params).fetchall()]

    def list_audit_logs(self, limit: int = 50) -> list[dict]:
        capped = min(max(limit, 1), 200)
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (capped,)).fetchall()
            return [dict(r) for r in rows]

    def get_or_create_session(self, session_id: str, language: str) -> dict:
        with self._conn(write=True) as conn:
            row = conn.execute("SELECT * FROM voice_sessions WHERE id = ?", (session_id,)).fetchone()
            if row:
                return dict(row)
            now = _utc_now_iso()
            conn.execute(
                """
                INSERT INTO voice_sessions
                    (id, language, turn_count, ai_disclosed, pending_action_json, last_committed_tx_ids_json, updated_at)
                VALUES (?, ?, 0, 0, NULL, NULL, ?)
                """,
                (session_id, language, now),
            )
            return {
                "id": session_id,
                "language": language,
                "turn_count": 0,
                "ai_disclosed": 0,
                "pending_action_json": None,
                "last_committed_tx_ids_json": None,
                "updated_at": now,
            }

    def get_pending_action(self, session_id: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute("SELECT pending_action_json FROM voice_sessions WHERE id = ?", (session_id,)).fetchone()
            if row and row["pending_action_json"]:
                return json.loads(row["pending_action_json"])
            return None

    def update_session(
        self,
        session_id: str,
        *,
        language: str,
        pending_action: dict | None,
        last_committed_tx_ids: list[int],
        updated_at: str,
    ) -> None:
        with self._conn(write=True) as conn:
            conn.execute(
                """
                UPDATE voice_sessions
                SET language = ?, turn_count = turn_count + 1, ai_disclosed = 1,
                    pending_action_json = ?, last_committed_tx_ids_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    language,
                    json.dumps(pending_action) if pending_action else None,
                    json.dumps(last_committed_tx_ids) if last_committed_tx_ids else None,
                    updated_at,
                    session_id,
                ),
            )

    def insert_voice_log(
        self,
        *,
        session_id: str,
        channel: str,
        utterance_enc: str | None,
        parsed_json: str,
        ai_reply_enc: str | None,
        model_used: str,
        latency_ms: int,
        created_at: str,
    ) -> int:
        with self._conn(write=True) as conn:
            cur = conn.execute(
                """
                INSERT INTO voice_logs
                    (session_id, channel, utterance_enc, parsed_json, ai_reply_enc, model_used, latency_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, channel, utterance_enc, parsed_json, ai_reply_enc, model_used, latency_ms, created_at),
            )
            return int(cur.lastrowid)

    def update_voice_log_latency(self, voice_log_id: int, total_ms: int) -> None:
        with self._conn(write=True) as conn:
            conn.execute(
                "UPDATE voice_logs SET latency_ms = ? WHERE id = ?",
                (max(0, int(total_ms)), voice_log_id),
            )

    def list_voice_history(self, limit: int = 40) -> list[dict]:
        capped = min(max(limit, 1), 200)
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT id, session_id, channel, utterance_enc, parsed_json, ai_reply_enc, model_used, latency_ms, created_at
                FROM voice_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (capped,),
            ).fetchall()
            return [dict(r) for r in rows]

    def ensure_default_settings(self, defaults: list[tuple[str, str]]) -> None:
        with self._conn(write=True) as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
                defaults,
            )

    def get_all_settings(self) -> dict[str, str]:
        with self._conn() as conn:
            rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def get_setting(self, key: str, default: str) -> str:
        with self._conn() as conn:
            row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else default

    def upsert_settings(self, updates: dict[str, str]) -> dict[str, str]:
        with self._conn(write=True) as conn:
            for k, v in updates.items():
                conn.execute(
                    "INSERT INTO app_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (k, v),
                )
            rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def wipe_demo_transcripts(self) -> int:
        with self._conn(write=True) as conn:
            cur = conn.execute("DELETE FROM voice_logs")
            deleted = cur.rowcount
            conn.execute("UPDATE transactions SET raw_utterance_enc = NULL WHERE raw_utterance_enc IS NOT NULL")
            conn.execute("UPDATE voice_sessions SET pending_action_json = NULL, last_committed_tx_ids_json = NULL")
            return deleted

    def get_user_by_email(self, email: str | None) -> dict | None:
        if not email or not email.strip():
            return None
        clean_email = normalize_email(email)
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (clean_email,)).fetchone()
            return dict(row) if row else None

    def get_user_by_phone(self, phone: str | None) -> dict | None:
        if not phone or not phone.strip():
            return None
        clean_phone = normalize_phone(phone)
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE phone = ? OR phone = ?",
                (clean_phone, phone.strip()),
            ).fetchone()
            return dict(row) if row else None

    def get_user_by_identifier(self, identifier: str | None) -> dict | None:
        clean = (identifier or "").strip()
        if not clean:
            return None
        if "@" in clean:
            return self.get_user_by_email(clean)
        user = self.get_user_by_phone(clean)
        if user:
            return user
        return self.get_user_by_email(clean)

    def get_user_by_id(self, user_id: int) -> dict | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (int(user_id),)).fetchone()
            return dict(row) if row else None

    def create_user(
        self,
        *,
        name: str,
        shop_name: str,
        phone: str,
        email: str | None = None,
        phone_enc: str | None = None,
        password_hash: str,
        preferred_language: str = "hi-IN",
        created_at: str | None = None,
    ) -> dict:
        now = created_at or _utc_now_iso()
        clean_phone = normalize_phone(phone)
        clean_email = normalize_email(email) if email and email.strip() else None
        try:
            with self._conn(write=True) as conn:
                cur = conn.execute(
                    """
                    INSERT INTO users (name, shop_name, phone, email, phone_enc, password_hash, preferred_language, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        name.strip(),
                        shop_name.strip(),
                        clean_phone,
                        clean_email,
                        phone_enc,
                        password_hash,
                        preferred_language,
                        now,
                    ),
                )
                uid = int(cur.lastrowid)
                row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
                return dict(row)
        except sqlite3.IntegrityError as exc:
            err_str = str(exc).lower()
            if "phone" in err_str:
                raise ValueError("An account with this mobile number already exists.") from exc
            if "email" in err_str and clean_email:
                raise ValueError("An account with this email already exists.") from exc
            raise ValueError("An account with these credentials already exists.") from exc

    def update_user_last_login(self, user_id: int, last_login_at: str) -> None:
        with self._conn(write=True) as conn:
            conn.execute(
                "UPDATE users SET last_login_at = ? WHERE id = ?",
                (last_login_at, int(user_id)),
            )

    def update_user_profile(
        self,
        user_id: int,
        *,
        name: str | None = None,
        shop_name: str | None = None,
        phone: str | None = None,
        email: str | None = None,
        preferred_language: str | None = None,
        password_hash: str | None = None,
    ) -> dict | None:
        updates: dict[str, str | None] = {}
        if name is not None:
            updates["name"] = name.strip()
        if shop_name is not None:
            updates["shop_name"] = shop_name.strip()
        if phone is not None:
            clean_phone = normalize_phone(phone)
            existing_phone = self.get_user_by_phone(clean_phone)
            if existing_phone and int(existing_phone["id"]) != int(user_id):
                raise ValueError("An account with this mobile number already exists.")
            updates["phone"] = clean_phone
        if email is not None:
            clean_email = normalize_email(email) if email and email.strip() else None
            if clean_email:
                existing_email = self.get_user_by_email(clean_email)
                if existing_email and int(existing_email["id"]) != int(user_id):
                    raise ValueError("An account with this email already exists.")
            updates["email"] = clean_email
        if preferred_language is not None:
            updates["preferred_language"] = preferred_language
        if password_hash is not None:
            updates["password_hash"] = password_hash

        if not updates:
            return self.get_user_by_id(user_id)

        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [int(user_id)]
        with self._conn(write=True) as conn:
            conn.execute(f"UPDATE users SET {set_clause} WHERE id = ?", values)
        return self.get_user_by_id(user_id)

    def for_user(self, user_id: int, preferred_language: str = "hi-IN") -> "SqliteKhataStore":
        """Return a dedicated SQLite database file scoped strictly to user_id."""
        if self._is_tenant:
            return self
        uid = int(user_id)
        with self._tenant_lock:
            cached = self._tenant_stores.get(uid)
            if cached is not None:
                return cached
            tenant_dir = self.db_path.parent / f"{self.db_path.stem}_tenants"
            tenant_path = tenant_dir / f"user_{uid}.db"
            store = SqliteKhataStore(db_path=tenant_path, is_tenant=True)
            store.ensure_default_settings(default_tenant_settings(preferred_language))
            self._tenant_stores[uid] = store
            return store
