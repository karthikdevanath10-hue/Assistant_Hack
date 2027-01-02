"""Supabase (PostgreSQL PostgREST) implementation of KhataStore using httpx.

Uses zero extra dependencies beyond ``httpx`` (already in requirements.txt),
supports multi-account isolation via ``user_id``, and preserves identical return
shapes to ``SqliteKhataStore`` and ``MongoKhataStore``.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from typing import Any, Iterator

import httpx

from app.db.store import (
    default_tenant_settings,
    group_transactions_by_customer,
    normalize_email,
    normalize_name,
    normalize_phone,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean_base_url(url: str) -> str:
    cleaned = url.strip().strip('"').strip("'").rstrip("/")
    for suffix in ("/rest/v1", "/rest/v1/"):
        if cleaned.endswith(suffix):
            cleaned = cleaned[: -len(suffix)]
    return cleaned.rstrip("/")


class SupabaseKhataStore:
    """Supabase PostgREST-backed store with per-user tenant isolation."""

    backend_name = "supabase"

    def __init__(
        self,
        supabase_url: str,
        secret_key: str,
        *,
        user_id: int | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self.base_url = _clean_base_url(supabase_url)
        self.rest_url = f"{self.base_url}/rest/v1"
        self.secret_key = secret_key.strip().strip('"').strip("'")
        self.user_id = user_id  # None = shared/demo scope (stored as user_id IS NULL)
        self.database_label = (
            f"supabase:user_{user_id}" if user_id is not None else "supabase:default"
        )
        self._client = client or httpx.Client(
            timeout=15.0,
            headers={
                "apikey": self.secret_key,
                "Authorization": f"Bearer {self.secret_key}",
                "Content-Type": "application/json",
            },
        )
        # Verify connectivity once on root construction
        if user_id is None:
            r = self._client.get(f"{self.rest_url}/app_settings", params={"select": "key", "limit": "1"})
            if r.status_code >= 400:
                raise RuntimeError(f"Supabase health check failed ({r.status_code}): {r.text[:180]}")

    # ─── Internal HTTP helpers ──────────────────────────────────────────────

    def _user_filter(self, params: dict[str, str] | None = None) -> dict[str, str]:
        p = dict(params or {})
        if self.user_id is None:
            p["user_id"] = "is.null"
        else:
            p["user_id"] = f"eq.{self.user_id}"
        return p

    def _settings_user_id(self) -> int:
        return int(self.user_id) if self.user_id is not None else 0

    def _get(self, table: str, params: dict[str, str]) -> list[dict[str, Any]]:
        r = self._client.get(f"{self.rest_url}/{table}", params=params)
        if r.status_code >= 400:
            raise RuntimeError(f"Supabase GET {table} failed ({r.status_code}): {r.text[:240]}")
        data = r.json()
        return data if isinstance(data, list) else []

    def _post(
        self,
        table: str,
        payload: dict[str, Any] | list[dict[str, Any]],
        *,
        prefer: str = "return=representation",
        params: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        r = self._client.post(
            f"{self.rest_url}/{table}",
            params=params or {},
            headers={"Prefer": prefer},
            json=payload,
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Supabase POST {table} failed ({r.status_code}): {r.text[:240]}")
        if not r.text.strip():
            return []
        data = r.json()
        return data if isinstance(data, list) else [data]

    def _patch(
        self,
        table: str,
        params: dict[str, str],
        payload: dict[str, Any],
        *,
        prefer: str = "return=representation",
    ) -> list[dict[str, Any]]:
        r = self._client.patch(
            f"{self.rest_url}/{table}",
            params=params,
            headers={"Prefer": prefer},
            json=payload,
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Supabase PATCH {table} failed ({r.status_code}): {r.text[:240]}")
        if not r.text.strip():
            return []
        data = r.json()
        return data if isinstance(data, list) else [data]

    def _delete(
        self,
        table: str,
        params: dict[str, str],
        *,
        prefer: str = "return=representation",
    ) -> list[dict[str, Any]]:
        r = self._client.delete(
            f"{self.rest_url}/{table}",
            params=params,
            headers={"Prefer": prefer},
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Supabase DELETE {table} failed ({r.status_code}): {r.text[:240]}")
        if not r.text.strip():
            return []
        data = r.json()
        return data if isinstance(data, list) else [data]

    def _customer_map(self) -> dict[int, dict[str, Any]]:
        return {int(c["id"]): c for c in self.list_customers_raw()}

    def _normalize_tx(self, row: dict[str, Any], customer_name: str | None = None) -> dict[str, Any]:
        out = dict(row)
        out["id"] = int(out["id"])
        out["customer_id"] = int(out["customer_id"])
        out["amount"] = round(float(out["amount"]), 2)
        out["confidence"] = float(out.get("confidence", 1.0))
        if customer_name is not None:
            out["customer_name"] = customer_name
        return out

    def _normalize_customer(self, row: dict[str, Any]) -> dict[str, Any]:
        out = dict(row)
        out["id"] = int(out["id"])
        out["reminder_opt_in"] = bool(out.get("reminder_opt_in", False))
        out["is_synthetic"] = bool(out.get("is_synthetic", False))
        return out

    # ─── Unit of work ───────────────────────────────────────────────────────

    @contextmanager
    def unit_of_work(self) -> Iterator[None]:
        yield

    # ─── Customers ──────────────────────────────────────────────────────────

    def count_customers(self) -> int:
        return len(self._get("customers", self._user_filter({"select": "id"})))

    def list_customers_raw(self) -> list[dict]:
        rows = self._get("customers", self._user_filter({"select": "*", "order": "name.asc"}))
        return [self._normalize_customer(r) for r in rows]

    def list_customer_names(self) -> list[str]:
        return [c["name"] for c in self.list_customers_raw()]

    def _compute_all_totals(self) -> dict[int, tuple[float, float]]:
        txs = self._get(
            "transactions",
            self._user_filter(
                {"select": "customer_id,amount,tx_type,status", "status": "eq.confirmed"}
            ),
        )
        totals: dict[int, list[float]] = {}
        for t in txs:
            cid = int(t["customer_id"])
            bucket = totals.setdefault(cid, [0.0, 0.0])
            amt = float(t["amount"])
            if t["tx_type"] == "credit":
                bucket[0] += amt
            elif t["tx_type"] == "payment":
                bucket[1] += amt
        return {cid: (round(v[0], 2), round(v[1], 2)) for cid, v in totals.items()}

    def list_customers_with_totals(self, search_query: str = "") -> list[dict]:
        customers = self.list_customers_raw()
        totals = self._compute_all_totals()
        q = normalize_name(search_query) if search_query else ""
        out: list[dict] = []
        for c in customers:
            if q and q not in normalize_name(c["name"]):
                continue
            cred, pay = totals.get(int(c["id"]), (0.0, 0.0))
            out.append(
                {
                    **c,
                    "total_credit": cred,
                    "total_payment": pay,
                    "balance": round(cred - pay, 2),
                }
            )
        return out

    def get_customer_by_id(self, customer_id: int) -> dict | None:
        rows = self._get(
            "customers",
            self._user_filter({"select": "*", "id": f"eq.{int(customer_id)}", "limit": "1"}),
        )
        return self._normalize_customer(rows[0]) if rows else None

    def get_customer_with_totals(self, customer_id: int) -> dict | None:
        cust = self.get_customer_by_id(customer_id)
        if not cust:
            return None
        txs = self._get(
            "transactions",
            self._user_filter(
                {
                    "select": "amount,tx_type",
                    "customer_id": f"eq.{int(customer_id)}",
                    "status": "eq.confirmed",
                }
            ),
        )
        cred = sum(float(t["amount"]) for t in txs if t["tx_type"] == "credit")
        pay = sum(float(t["amount"]) for t in txs if t["tx_type"] == "payment")
        return {
            **cust,
            "total_credit": round(cred, 2),
            "total_payment": round(pay, 2),
            "balance": round(cred - pay, 2),
        }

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
        payload: dict[str, Any] = {
            "user_id": self.user_id,
            "name": name,
            "normalized_name": normalize_name(name),
            "phone_enc": phone_enc,
            "reminder_opt_in": bool(reminder_opt_in),
            "preferred_language": preferred_language,
            "is_synthetic": bool(is_synthetic),
            "created_at": created_at or _utc_now_iso(),
        }
        rows = self._post("customers", payload)
        return self._normalize_customer(rows[0])

    def update_customer(
        self,
        customer_id: int,
        *,
        name: str,
        phone_enc: str | None,
        reminder_opt_in: bool,
        preferred_language: str,
    ) -> dict | None:
        rows = self._patch(
            "customers",
            self._user_filter({"id": f"eq.{int(customer_id)}"}),
            {
                "name": name,
                "normalized_name": normalize_name(name),
                "phone_enc": phone_enc,
                "reminder_opt_in": bool(reminder_opt_in),
                "preferred_language": preferred_language,
            },
        )
        return self._normalize_customer(rows[0]) if rows else None

    def delete_customer(self, customer_id: int) -> bool:
        rows = self._delete("customers", self._user_filter({"id": f"eq.{int(customer_id)}"}))
        return bool(rows)

    def get_customer_balance(self, customer_id: int) -> float:
        cust = self.get_customer_with_totals(customer_id)
        return float(cust["balance"]) if cust else 0.0

    # ─── Transactions & Dashboard ───────────────────────────────────────────

    def get_dashboard_summary(self, today_str: str, recent_limit: int = 12) -> dict:
        customers = self._customer_map()
        txs = self._get(
            "transactions",
            self._user_filter({"select": "*", "status": "eq.confirmed", "order": "id.desc"}),
        )
        today_credit = 0.0
        today_payment = 0.0
        total_credit = 0.0
        total_payment = 0.0
        per_cust: dict[int, float] = {}
        today_credit_rows: list[dict[str, Any]] = []
        today_payment_rows: list[dict[str, Any]] = []
        recent: list[dict[str, Any]] = []

        for raw in txs:
            cid = int(raw["customer_id"])
            cname = customers.get(cid, {}).get("name", f"Customer #{cid}")
            tx = self._normalize_tx(raw, customer_name=cname)
            amt = tx["amount"]
            if len(recent) < recent_limit:
                recent.append(tx)
            if tx["tx_type"] == "credit":
                total_credit += amt
                per_cust[cid] = per_cust.get(cid, 0.0) + amt
                if str(tx["transaction_date"]) == today_str:
                    today_credit += amt
                    today_credit_rows.append(
                        {"customer_id": cid, "customer_name": cname, "amount": amt}
                    )
            elif tx["tx_type"] == "payment":
                total_payment += amt
                per_cust[cid] = per_cust.get(cid, 0.0) - amt
                if str(tx["transaction_date"]) == today_str:
                    today_payment += amt
                    today_payment_rows.append(
                        {"customer_id": cid, "customer_name": cname, "amount": amt}
                    )

        debtors = [
            {
                "customer_id": cid,
                "customer_name": customers.get(cid, {}).get("name", f"Customer #{cid}"),
                "amount": round(bal, 2),
                "tx_count": 1,
            }
            for cid, bal in per_cust.items()
            if bal > 0
        ]
        debtors.sort(key=lambda item: (-item["amount"], item["customer_name"].lower()))

        return {
            "today_credit": round(today_credit, 2),
            "today_payment": round(today_payment, 2),
            "total_outstanding": round(total_credit - total_payment, 2),
            "total_customers": len(customers),
            "recent_transactions": recent,
            "today_credit_customers": group_transactions_by_customer(today_credit_rows),
            "today_payment_customers": group_transactions_by_customer(today_payment_rows),
            "outstanding_customers": debtors,
        }

    def list_customer_transactions(self, customer_id: int) -> list[dict]:
        cust = self.get_customer_by_id(customer_id)
        cname = cust["name"] if cust else f"Customer #{customer_id}"
        rows = self._get(
            "transactions",
            self._user_filter(
                {
                    "select": "*",
                    "customer_id": f"eq.{int(customer_id)}",
                    "status": "neq.voided",
                    "order": "transaction_date.desc,id.desc",
                }
            ),
        )
        return [self._normalize_tx(r, customer_name=cname) for r in rows]

    def list_all_transactions(self) -> list[dict]:
        customers = self._customer_map()
        rows = self._get(
            "transactions",
            self._user_filter(
                {
                    "select": "*",
                    "status": "neq.voided",
                    "order": "transaction_date.desc,id.desc",
                }
            ),
        )
        return [
            self._normalize_tx(
                r,
                customer_name=customers.get(int(r["customer_id"]), {}).get(
                    "name", f"Customer #{r['customer_id']}"
                ),
            )
            for r in rows
        ]

    def get_customer_recent_confirmed_transactions(self, customer_id: int, limit: int = 3) -> list[dict]:
        cust = self.get_customer_by_id(customer_id)
        cname = cust["name"] if cust else f"Customer #{customer_id}"
        rows = self._get(
            "transactions",
            self._user_filter(
                {
                    "select": "*",
                    "customer_id": f"eq.{int(customer_id)}",
                    "status": "eq.confirmed",
                    "order": "id.desc",
                    "limit": str(int(limit)),
                }
            ),
        )
        return [self._normalize_tx(r, customer_name=cname) for r in rows]

    def list_date_transactions(self, tx_type: str | None, target_date: str) -> list[dict]:
        customers = self._customer_map()
        params = self._user_filter(
            {
                "select": "*",
                "status": "eq.confirmed",
                "transaction_date": f"eq.{target_date}",
                "order": "id.desc",
            }
        )
        if tx_type:
            params["tx_type"] = f"eq.{tx_type}"
        rows = self._get("transactions", params)
        return [
            self._normalize_tx(
                r,
                customer_name=customers.get(int(r["customer_id"]), {}).get(
                    "name", f"Customer #{r['customer_id']}"
                ),
            )
            for r in rows
        ]

    def get_date_tx_sum(self, tx_type: str, target_date: str) -> float:
        rows = self.list_date_transactions(tx_type, target_date)
        return round(sum(float(r["amount"]) for r in rows), 2)

    def get_total_outstanding(self) -> float:
        txs = self._get(
            "transactions",
            self._user_filter({"select": "amount,tx_type", "status": "eq.confirmed"}),
        )
        cred = sum(float(t["amount"]) for t in txs if t["tx_type"] == "credit")
        pay = sum(float(t["amount"]) for t in txs if t["tx_type"] == "payment")
        return round(cred - pay, 2)

    def get_top_debtor(self) -> tuple[str, float] | None:
        customers = self.list_customers_with_totals()
        debtors = [(c["name"], float(c["balance"])) for c in customers if float(c["balance"]) > 0]
        if not debtors:
            return None
        debtors.sort(key=lambda item: (-item[1], item[0].lower()))
        return debtors[0]

    def get_transaction_with_customer(self, tx_id: int) -> dict | None:
        rows = self._get(
            "transactions",
            self._user_filter({"select": "*", "id": f"eq.{int(tx_id)}", "limit": "1"}),
        )
        if not rows:
            return None
        tx = rows[0]
        cust = self.get_customer_by_id(int(tx["customer_id"]))
        return self._normalize_tx(tx, customer_name=cust["name"] if cust else "")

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
        inserted = self._post(
            "transactions",
            {
                "user_id": self.user_id,
                "customer_id": int(customer_id),
                "amount": round(float(amount), 2),
                "tx_type": tx_type,
                "transaction_date": transaction_date,
                "status": status,
                "source_session_id": source_session_id,
                "raw_utterance_enc": raw_utterance_enc,
                "note": note,
                "confidence": float(confidence),
                "created_at": now,
                "updated_at": now,
            },
        )[0]
        tx = self._normalize_tx(inserted, customer_name=customer_name)
        self._post(
            "audit_logs",
            {
                "user_id": self.user_id,
                "transaction_id": tx["id"],
                "action": audit_action,
                "old_value_json": None,
                "new_value_json": audit_new_value
                or {
                    "customer_id": int(customer_id),
                    "amount": tx["amount"],
                    "tx_type": tx_type,
                    "date": transaction_date,
                },
                "reason": audit_reason,
                "created_at": now,
            },
            prefer="return=minimal",
        )
        return tx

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
        self._patch(
            "transactions",
            self._user_filter({"id": f"eq.{int(tx_id)}"}),
            {
                "amount": round(float(new_amount), 2),
                "tx_type": new_tx_type,
                "updated_at": updated_at,
            },
            prefer="return=minimal",
        )
        self._post(
            "audit_logs",
            {
                "user_id": self.user_id,
                "transaction_id": int(tx_id),
                "action": "correction",
                "old_value_json": {"amount": round(float(old_amount), 2), "tx_type": old_tx_type},
                "new_value_json": {"amount": round(float(new_amount), 2), "tx_type": new_tx_type},
                "reason": reason,
                "created_at": updated_at,
            },
            prefer="return=minimal",
        )

    def export_transactions(self, customer_id: int | None = None) -> list[dict]:
        customers = self._customer_map()
        params = self._user_filter({"select": "*", "order": "transaction_date.desc,id.desc"})
        if customer_id is not None:
            params["customer_id"] = f"eq.{int(customer_id)}"
        rows = self._get("transactions", params)
        return [
            self._normalize_tx(
                r,
                customer_name=customers.get(int(r["customer_id"]), {}).get(
                    "name", f"Customer #{r['customer_id']}"
                ),
            )
            for r in rows
        ]

    # ─── Audit & Voice Logs ─────────────────────────────────────────────────

    def list_audit_logs(self, limit: int = 50) -> list[dict]:
        rows = self._get(
            "audit_logs",
            self._user_filter({"select": "*", "order": "id.desc", "limit": str(int(limit))}),
        )
        out = []
        for r in rows:
            item = dict(r)
            if isinstance(item.get("old_value_json"), (dict, list)):
                item["old_value_json"] = json.dumps(item["old_value_json"])
            if isinstance(item.get("new_value_json"), (dict, list)):
                item["new_value_json"] = json.dumps(item["new_value_json"])
            out.append(item)
        return out

    def get_or_create_session(self, session_id: str, language: str) -> dict:
        rows = self._get(
            "voice_sessions",
            {"select": "*", "id": f"eq.{session_id}", "limit": "1"},
        )
        if rows:
            s = dict(rows[0])
            s["ai_disclosed"] = int(bool(s.get("ai_disclosed", False)))
            s["pending_action_json"] = (
                json.dumps(s["pending_action_json"])
                if isinstance(s.get("pending_action_json"), (dict, list))
                else s.get("pending_action_json")
            )
            s["last_committed_tx_ids_json"] = (
                json.dumps(s["last_committed_tx_ids_json"])
                if isinstance(s.get("last_committed_tx_ids_json"), (dict, list))
                else s.get("last_committed_tx_ids_json")
            )
            return s

        now = _utc_now_iso()
        inserted = self._post(
            "voice_sessions",
            {
                "id": session_id,
                "user_id": self.user_id,
                "language": language,
                "turn_count": 0,
                "ai_disclosed": False,
                "pending_action_json": None,
                "last_committed_tx_ids_json": None,
                "updated_at": now,
            },
        )[0]
        inserted["ai_disclosed"] = 0
        return inserted

    def get_pending_action(self, session_id: str) -> dict | None:
        rows = self._get(
            "voice_sessions",
            {"select": "pending_action_json", "id": f"eq.{session_id}", "limit": "1"},
        )
        if not rows:
            return None
        val = rows[0].get("pending_action_json")
        if isinstance(val, dict):
            return val
        if isinstance(val, str) and val:
            return json.loads(val)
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
        existing = self._get(
            "voice_sessions",
            {"select": "turn_count", "id": f"eq.{session_id}", "limit": "1"},
        )
        turn_count = int(existing[0]["turn_count"]) + 1 if existing else 1
        self._patch(
            "voice_sessions",
            {"id": f"eq.{session_id}"},
            {
                "language": language,
                "turn_count": turn_count,
                "ai_disclosed": True,
                "pending_action_json": pending_action,
                "last_committed_tx_ids_json": last_committed_tx_ids,
                "updated_at": updated_at,
            },
            prefer="return=minimal",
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
        parsed_val: Any = None
        if parsed_json:
            try:
                parsed_val = json.loads(parsed_json) if isinstance(parsed_json, str) else parsed_json
            except Exception:
                parsed_val = None
        row = self._post(
            "voice_logs",
            {
                "user_id": self.user_id,
                "session_id": session_id,
                "channel": channel,
                "utterance_enc": utterance_enc,
                "parsed_json": parsed_val,
                "ai_reply_enc": ai_reply_enc,
                "model_used": model_used,
                "latency_ms": int(latency_ms),
                "created_at": created_at,
            },
        )[0]
        return int(row["id"])

    def update_voice_log_latency(self, voice_log_id: int, total_ms: int) -> None:
        self._patch(
            "voice_logs",
            {"id": f"eq.{int(voice_log_id)}"},
            {"latency_ms": int(total_ms)},
            prefer="return=minimal",
        )

    def list_voice_history(self, limit: int = 40) -> list[dict]:
        rows = self._get(
            "voice_logs",
            self._user_filter({"select": "*", "order": "id.desc", "limit": str(int(limit))}),
        )
        out = []
        for r in rows:
            item = dict(r)
            if isinstance(item.get("parsed_json"), (dict, list)):
                item["parsed_json"] = json.dumps(item["parsed_json"])
            out.append(item)
        return out

    # ─── Settings & Privacy ─────────────────────────────────────────────────

    def ensure_default_settings(self, defaults: list[tuple[str, str]]) -> None:
        existing = self.get_all_settings()
        uid = self._settings_user_id()
        missing = [
            {"user_id": uid, "key": k, "value": str(v)}
            for k, v in defaults
            if k not in existing
        ]
        if missing:
            self._post(
                "app_settings",
                missing,
                prefer="resolution=ignore-duplicates,return=minimal",
            )

    def get_all_settings(self) -> dict[str, str]:
        rows = self._get(
            "app_settings",
            {"select": "key,value", "user_id": f"eq.{self._settings_user_id()}"},
        )
        return {str(r["key"]): str(r["value"]) for r in rows}

    def get_setting(self, key: str, default: str) -> str:
        rows = self._get(
            "app_settings",
            {
                "select": "value",
                "user_id": f"eq.{self._settings_user_id()}",
                "key": f"eq.{key}",
                "limit": "1",
            },
        )
        return str(rows[0]["value"]) if rows else default

    def upsert_settings(self, updates: dict[str, str]) -> dict[str, str]:
        uid = self._settings_user_id()
        payload = [{"user_id": uid, "key": k, "value": str(v)} for k, v in updates.items()]
        if payload:
            self._post(
                "app_settings",
                payload,
                params={"on_conflict": "user_id,key"},
                prefer="resolution=merge-duplicates,return=minimal",
            )
        return self.get_all_settings()

    def wipe_demo_transcripts(self) -> int:
        deleted = self._delete("voice_logs", self._user_filter({"id": "gt.0"}))
        self._patch(
            "voice_sessions",
            self._user_filter({}),
            {"pending_action_json": None, "last_committed_tx_ids_json": None},
            prefer="return=minimal",
        )
        return len(deleted)

    # ─── Users & Multi-Tenant Isolation ─────────────────────────────────────

    def get_user_by_email(self, email: str | None) -> dict | None:
        norm = normalize_email(email or "")
        if not norm:
            return None
        rows = self._get("users", {"select": "*", "email": f"eq.{norm}", "limit": "1"})
        return dict(rows[0]) if rows else None

    def get_user_by_phone(self, phone: str | None) -> dict | None:
        norm = normalize_phone(phone or "")
        if not norm:
            return None
        rows = self._get("users", {"select": "*", "phone": f"eq.{norm}", "limit": "1"})
        return dict(rows[0]) if rows else None

    def get_user_by_identifier(self, identifier: str | None) -> dict | None:
        raw = (identifier or "").strip()
        if not raw:
            return None
        if "@" in raw:
            return self.get_user_by_email(raw)
        return self.get_user_by_phone(raw) or self.get_user_by_email(raw)

    def get_user_by_id(self, user_id: int) -> dict | None:
        rows = self._get("users", {"select": "*", "id": f"eq.{int(user_id)}", "limit": "1"})
        return dict(rows[0]) if rows else None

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
        norm_phone = normalize_phone(phone)
        norm_email = normalize_email(email or "") or None
        if norm_phone and self.get_user_by_phone(norm_phone):
            raise ValueError("An account with this mobile number already exists.")
        if norm_email and self.get_user_by_email(norm_email):
            raise ValueError("An account with this email already exists.")
        row = self._post(
            "users",
            {
                "name": name.strip(),
                "shop_name": shop_name.strip(),
                "phone": norm_phone,
                "email": norm_email,
                "phone_enc": phone_enc,
                "password_hash": password_hash,
                "preferred_language": preferred_language or "hi-IN",
                "created_at": created_at or _utc_now_iso(),
            },
        )[0]
        uid = int(row["id"])
        tenant = self.for_user(uid, preferred_language=preferred_language or "hi-IN")
        tenant.ensure_default_settings(default_tenant_settings(preferred_language or "hi-IN"))
        return dict(row)

    def update_user_last_login(self, user_id: int, last_login_at: str) -> None:
        self._patch(
            "users",
            {"id": f"eq.{int(user_id)}"},
            {"last_login_at": last_login_at},
            prefer="return=minimal",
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
        updates: dict[str, Any] = {}
        if name is not None:
            updates["name"] = name.strip()
        if shop_name is not None:
            updates["shop_name"] = shop_name.strip()
        if phone is not None:
            updates["phone"] = normalize_phone(phone)
        if email is not None:
            updates["email"] = normalize_email(email) or None
        if preferred_language is not None:
            updates["preferred_language"] = preferred_language
        if password_hash is not None:
            updates["password_hash"] = password_hash
        if not updates:
            return self.get_user_by_id(user_id)
        rows = self._patch("users", {"id": f"eq.{int(user_id)}"}, updates)
        return dict(rows[0]) if rows else None

    def for_user(self, user_id: int, preferred_language: str = "hi-IN") -> "SupabaseKhataStore":
        tenant = SupabaseKhataStore(
            self.base_url,
            self.secret_key,
            user_id=int(user_id),
            client=self._client,
        )
        tenant.ensure_default_settings(default_tenant_settings(preferred_language or "hi-IN"))
        return tenant
