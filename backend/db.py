import json
import os
import sqlite3
import uuid
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

_RAW_URL = os.getenv("DATABASE_URL", "./rozgaar.db")
# Strip sqlite:/// prefix if present, resolve relative to project root
if _RAW_URL.startswith("sqlite:///"):
    _DB_PATH = Path(_RAW_URL[len("sqlite:///"):])
else:
    _DB_PATH = Path(_RAW_URL)

if not _DB_PATH.is_absolute():
    _DB_PATH = Path(__file__).parent.parent / _DB_PATH

PROVIDERS_JSON = Path(__file__).parent.parent / "data" / "providers.json"

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

_DDL = """
CREATE TABLE IF NOT EXISTS providers (
    provider_id          TEXT PRIMARY KEY,
    name                 TEXT,
    category             TEXT,
    sub_categories       TEXT,
    specialization_level TEXT,
    area                 TEXT,
    city                 TEXT,
    lat                  REAL,
    lng                  REAL,
    rating               REAL,
    reviews_count        INTEGER,
    last_review_days_ago INTEGER,
    on_time_score        REAL,
    cancellation_rate    REAL,
    capacity_per_day     INTEGER,
    current_bookings     INTEGER,
    price_visit_fee      INTEGER,
    price_per_hour       INTEGER,
    languages            TEXT,
    verified             INTEGER,
    response_rate        REAL,
    availability_slots   TEXT
);

CREATE TABLE IF NOT EXISTS bookings (
    id                   TEXT PRIMARY KEY,
    session_id           TEXT,
    provider_id          TEXT,
    service_type         TEXT,
    complexity           TEXT,
    scheduled_at         TEXT,
    status               TEXT DEFAULT 'confirmed',
    user_location        TEXT,
    estimated_price_min  INTEGER,
    estimated_price_max  INTEGER,
    price_breakdown      TEXT,
    receipt_json         TEXT,
    agent_trace_id       TEXT,
    created_at           TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS agent_traces (
    id           TEXT PRIMARY KEY,
    booking_id   TEXT,
    session_id   TEXT,
    steps        TEXT,
    total_tokens INTEGER,
    latency_ms   INTEGER,
    created_at   TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS notifications (
    id                TEXT PRIMARY KEY,
    booking_id        TEXT,
    recipient_type    TEXT,
    message           TEXT,
    notification_type TEXT,
    scheduled_at      TEXT,
    status            TEXT DEFAULT 'simulated',
    created_at        TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS disputes (
    id           TEXT PRIMARY KEY,
    booking_id   TEXT,
    dispute_type TEXT,
    description  TEXT,
    resolution   TEXT,
    status       TEXT DEFAULT 'open',
    created_at   TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT UNIQUE,
    description TEXT
);

CREATE TABLE IF NOT EXISTS calendar_events (
    id           TEXT PRIMARY KEY,
    booking_id   TEXT REFERENCES bookings(id),
    provider_id  TEXT,
    event_title  TEXT,
    start_time   TEXT,
    end_time     TEXT,
    location     TEXT,
    status       TEXT DEFAULT 'scheduled',
    created_at   TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS users (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    phone        TEXT UNIQUE NOT NULL,
    email        TEXT,
    role         TEXT DEFAULT 'user',
    password     TEXT NOT NULL,
    created_at   TEXT DEFAULT (datetime('now'))
);
"""

# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------

def get_db() -> sqlite3.Connection:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------------------------------------------------------------
# Seed
# ---------------------------------------------------------------------------

def load_providers_from_json() -> None:
    with open(PROVIDERS_JSON, encoding="utf-8") as f:
        providers = json.load(f)

    conn = get_db()
    try:
        seen_categories: set = set()

        for p in providers:
            conn.execute(
                """
                INSERT OR IGNORE INTO providers (
                    provider_id, name, category, sub_categories,
                    specialization_level, area, city, lat, lng,
                    rating, reviews_count, last_review_days_ago,
                    on_time_score, cancellation_rate, capacity_per_day,
                    current_bookings, price_visit_fee, price_per_hour,
                    languages, verified, response_rate, availability_slots
                ) VALUES (
                    :provider_id, :name, :category, :sub_categories,
                    :specialization_level, :area, :city, :lat, :lng,
                    :rating, :reviews_count, :last_review_days_ago,
                    :on_time_score, :cancellation_rate, :capacity_per_day,
                    :current_bookings, :price_visit_fee, :price_per_hour,
                    :languages, :verified, :response_rate, :availability_slots
                )
                """,
                {
                    **p,
                    "sub_categories":     json.dumps(p["sub_categories"],     ensure_ascii=False),
                    "languages":          json.dumps(p["languages"],           ensure_ascii=False),
                    "availability_slots": json.dumps(p["availability_slots"],  ensure_ascii=False),
                    "verified":           1 if p["verified"] else 0,
                },
            )
            seen_categories.add(p["category"])

        for cat in seen_categories:
            conn.execute(
                "INSERT OR IGNORE INTO categories (name, description) VALUES (?, ?)",
                (cat, f"{cat} services"),
            )

        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Init
# ---------------------------------------------------------------------------

def init_db() -> None:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_db()
    try:
        conn.executescript(_DDL)
        conn.commit()
    finally:
        conn.close()
    load_providers_from_json()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def generate_booking_id() -> str:
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id FROM bookings ORDER BY created_at DESC, id DESC LIMIT 1"
        ).fetchone()
    finally:
        conn.close()

    if row is None:
        return "RZG-2026-0001"

    last_id: str = row["id"]
    try:
        number = int(last_id.split("-")[-1]) + 1
    except (ValueError, IndexError):
        number = 1
    return f"RZG-2026-{number:04d}"


def generate_trace_id() -> str:
    return f"trace_{uuid.uuid4().hex[:12]}"


def generate_notification_id() -> str:
    return f"notif_{uuid.uuid4().hex[:10]}"


def generate_dispute_id() -> str:
    return f"disp_{uuid.uuid4().hex[:10]}"


def generate_calendar_id() -> str:
    return f"cal_{uuid.uuid4().hex[:10]}"


def generate_user_id() -> str:
    return f"usr_{uuid.uuid4().hex[:10]}"


if __name__ == "__main__":
    init_db()
    print(f"Database initialised at: {_DB_PATH}")
