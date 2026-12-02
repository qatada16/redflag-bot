"""The shared case store: a Postgres database (Neon) that every copy of the bot and the website uses.

Why it exists: the bot on Render and the website on someone's laptop are different machines, and a
case saved as a file on one is invisible to the other (Render's free disk is also wiped on every
restart). With CASE_DB_URL set, every finished case is also written here, and the website reads
the cases from here too, so a WhatsApp test made anywhere shows up on the doctors' dashboard.

- It is best-effort and never raises: the local case file is always written first, so a database
  outage costs nothing but the sharing. The patient's reply is sent before any of this runs.
- With CASE_DB_URL unset, everything works as before, from local files only.
- The URL holds the password, so no message here ever includes it: errors are logged by type only.
- One table, created on first use. The record is stored as JSON exactly as the case file is, with no
  phone number (the patient is a hash of the sender).
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time

logger = logging.getLogger(__name__)

CONNECT_TIMEOUT_S = 15      # a sleeping Neon database needs a few seconds to wake up
ATTEMPTS = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    case_id    text PRIMARY KEY,
    patient_id text,
    esi        integer NOT NULL,
    record     jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
)
"""
UPSERT = """
INSERT INTO cases (case_id, patient_id, esi, record) VALUES (%s, %s, %s, %s::jsonb)
ON CONFLICT (case_id) DO UPDATE
SET patient_id = EXCLUDED.patient_id, esi = EXCLUDED.esi, record = EXCLUDED.record, updated_at = now()
"""

_schema_ready = False
_lock = threading.Lock()


SCHEMES = ("postgresql://", "postgres://")


def url() -> str:
    """CASE_DB_URL, cut to its first connection string: a value pasted twice ("...requirepostgresql://...")
    is the usual copy-paste slip, and the database rejects it as a whole."""
    value = os.getenv("CASE_DB_URL", "").strip().strip('"').strip("'")
    starts = sorted(i for scheme in SCHEMES for i in [value.find(scheme, 1)] if i > 0)
    return value[:starts[0]] if starts else value


def enabled() -> bool:
    return bool(url())


def _why(error: Exception) -> str:
    """An error as text without its message, which could carry the host or user name."""
    code = getattr(error, "sqlstate", None)
    return f"{type(error).__name__}" + (f" {code}" if code else "")


def _connect():
    import psycopg      # imported here so the bot runs without the driver when the store is off

    return psycopg.connect(url(), connect_timeout=CONNECT_TIMEOUT_S, autocommit=True)


def _prepare(conn) -> None:
    global _schema_ready
    if not _schema_ready:
        with _lock:
            if not _schema_ready:
                conn.execute(SCHEMA)
                _schema_ready = True


_conn = None                  # one connection, reused: opening a new one costs 1 to 3 seconds
_conn_lock = threading.Lock()


def _run(action, what: str):
    """Run action(conn) on the shared connection, reconnecting once if it broke (Neon drops idle ones).
    Returns (ok, result); never raises."""
    global _conn
    last = None
    for attempt in range(ATTEMPTS):
        try:
            with _conn_lock:
                if _conn is None or getattr(_conn, "closed", False):
                    _conn = _connect()
                _prepare(_conn)
                return True, action(_conn)
        except Exception as error:               # a database problem must never reach the patient
            last = error
            with _conn_lock:
                try:
                    if _conn is not None:
                        _conn.close()
                except Exception:
                    pass
                _conn = None
            time.sleep(1 if attempt + 1 < ATTEMPTS else 0)
    logger.warning(f"Case store: {what} failed ({_why(last)}); the local copy is unaffected")
    return False, None


def save(record: dict) -> bool:
    """Write one case. True if it is in the shared store, False if the store is off or unreachable."""
    if not enabled() or not record.get("case_id"):
        return False
    payload = json.dumps(record, ensure_ascii=False, default=str)
    ok, _ = _run(lambda conn: conn.execute(
        UPSERT, (record["case_id"], record.get("patient_id"), int(record.get("esi", 0)), payload)),
        f"saving {record['case_id']}")
    if ok:
        logger.info(f"Case {record['case_id']} saved to the shared case store")
    return ok


def load_all() -> list[dict]:
    """Every case in the store, each with "_created" (seconds since 1970). [] if off or unreachable."""
    if not enabled():
        return []
    ok, rows = _run(lambda conn: conn.execute(
        "SELECT record, extract(epoch FROM created_at) FROM cases").fetchall(), "reading the cases")
    cases = []
    for record, created in rows or []:
        record = json.loads(record) if isinstance(record, str) else dict(record)
        record["_created"] = float(created)
        cases.append(record)
    return cases


def signature() -> tuple[int, float] | None:
    """(number of cases, when the newest changed): a cheap query to notice a new case. None if off/unreachable."""
    if not enabled():
        return None
    ok, row = _run(lambda conn: conn.execute(
        "SELECT count(*), coalesce(extract(epoch FROM max(updated_at)), 0) FROM cases").fetchone(),
        "checking for new cases")
    return (int(row[0]), float(row[1])) if ok and row else None
