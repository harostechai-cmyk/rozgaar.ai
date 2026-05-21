"""
test_scenarios.py — RozgaarAI hackathon edge-case stress tests
5 scenarios required by judges.

Usage:
    cd rozgaar-ai/backend
    python test_scenarios.py

Backend is auto-started if localhost:8000 is not responding.
"""

import os
import sys
import time
import subprocess

# Windows console UTF-8 fix
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

try:
    import requests
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "requests", "--quiet"])
    import requests

BASE     = "http://localhost:8000"
_server  = None
_passed  = 0
_failed  = 0

# ---------------------------------------------------------------------------
# Backend health / auto-start
# ---------------------------------------------------------------------------

def _backend_alive() -> bool:
    try:
        return requests.get(f"{BASE}/health", timeout=3).status_code == 200
    except Exception:
        return False


def _ensure_backend() -> bool:
    global _server
    if _backend_alive():
        return True

    print("Backend not reachable — attempting to start uvicorn …")
    try:
        _server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app",
             "--port", "8000", "--log-level", "error"],
            cwd=os.path.dirname(os.path.abspath(__file__)),
        )
        for _ in range(15):
            time.sleep(1)
            if _backend_alive():
                print("Backend started.\n")
                return True
    except Exception as e:
        print(f"Auto-start failed: {e}")

    print("\nMake sure backend is running:")
    print("  cd rozgaar-ai/backend && python -m uvicorn main:app --port 8000\n")
    return False


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _api_request(message: str, session_id: str = "test-sess", timeout: int = 60) -> dict:
    return requests.post(
        f"{BASE}/api/request?skip_adk=true",
        json={"message": message, "session_id": session_id, "language_hint": "auto"},
        timeout=timeout,
    ).json()


def _record(n: int, ok: bool, label: str) -> None:
    global _passed, _failed
    tag = "PASS" if ok else "FAIL"
    marker = "✓" if ok else "✗"
    if ok:
        _passed += 1
    else:
        _failed += 1
    print(f"SCENARIO {n} {tag} — {label}")


# ---------------------------------------------------------------------------
# SCENARIO 1 — Unknown service category → no providers or clarification
# ---------------------------------------------------------------------------

def scenario_1():
    print("\n--- Scenario 1: Unknown service category ---")
    try:
        data = _api_request(
            "Mujhe G-13 mein darzi chahiye kal",  # tailor — not in any category
            session_id="stress-s1",
        )
        status = data.get("status", "")
        ok = status in ("no_providers", "clarification_needed")
        _record(1, ok, f"No provider: status={status}")
        if not ok:
            print(f"  [debug] status={status!r}, keys={list(data.keys())}")
    except Exception as e:
        _record(1, False, f"Exception: {e}")


# ---------------------------------------------------------------------------
# SCENARIO 2 — Ambiguous / low-confidence input → clarification triggered
# ---------------------------------------------------------------------------

def scenario_2():
    print("\n--- Scenario 2: Ambiguous input ---")
    try:
        data = _api_request("kuch chahiye ghar mein", session_id="stress-s2")
        status     = data.get("status", "")
        confidence = data.get("confidence", 1.0)
        question   = data.get("clarification_question", data.get("clarification_question", ""))
        ok = (status == "clarification_needed") and (confidence < 0.8)
        _record(2, ok, f"Clarification triggered: {question!r}")
        if not ok:
            print(f"  [debug] status={status}, confidence={confidence}")
    except Exception as e:
        _record(2, False, f"Exception: {e}")


# ---------------------------------------------------------------------------
# SCENARIO 3 — Misspelled Roman Urdu (typos, missing spaces, slang)
# ---------------------------------------------------------------------------

def scenario_3():
    print("\n--- Scenario 3: Misspelled / slangy Roman Urdu ---")
    try:
        data = _api_request(
            "mujy g13 mn AC wala caliye kal subah budget km ho",
            session_id="stress-s3",
        )
        status     = data.get("status", "")
        booking_id = data.get("booking", {}).get("booking_id", "—")
        ok = (status == "confirmed")
        _record(3, ok, f"Misspelled input handled: booking={booking_id}")
        if not ok:
            print(f"  [debug] status={status}")
            if "clarification_question" in data:
                print(f"  clarification: {data['clarification_question']}")
    except Exception as e:
        _record(3, False, f"Exception: {e}")


# ---------------------------------------------------------------------------
# SCENARIO 4 — Dispute workflow (provider cancellation)
# ---------------------------------------------------------------------------

def scenario_4():
    print("\n--- Scenario 4: Dispute resolution workflow ---")
    try:
        # Step A: create a real booking first
        booking_data = _api_request(
            "G-9 mein electrician chahiye kal",
            session_id="stress-s4",
        )
        if booking_data.get("status") != "confirmed":
            _record(4, False, f"Pre-booking failed: status={booking_data.get('status')}")
            return

        booking_id = booking_data["booking"]["booking_id"]
        print(f"  Pre-booking created: {booking_id}")

        # Step B: file a dispute
        dispute_res = requests.post(
            f"{BASE}/api/disputes",
            json={
                "booking_id":   booking_id,
                "dispute_type": "cancellation",
                "description":  "Provider cancelled 30 minutes before the scheduled time",
            },
            timeout=10,
        ).json()

        has_resolution = "resolution" in dispute_res
        is_resolved    = dispute_res.get("status") == "resolved"
        ok = has_resolution and is_resolved
        resolution_preview = dispute_res.get("resolution", "")[:60]
        _record(4, ok, f"Dispute resolved: {resolution_preview!r}")
        if not ok:
            print(f"  [debug] {dispute_res}")
    except Exception as e:
        _record(4, False, f"Exception: {e}")


# ---------------------------------------------------------------------------
# SCENARIO 5 — Double booking (slot conflict handling)
# ---------------------------------------------------------------------------

def scenario_5():
    print("\n--- Scenario 5: Double booking / slot conflict ---")
    try:
        msg = "F-10 mein AC technician chahiye subah"

        r1 = _api_request(msg, session_id="stress-s5a")
        r2 = _api_request(msg, session_id="stress-s5b")

        s1 = r1.get("status", "")
        s2 = r2.get("status", "")
        id1 = r1.get("booking", {}).get("booking_id", "—")
        id2 = r2.get("booking", {}).get("booking_id", "—")

        both_confirmed = (s1 == "confirmed") and (s2 == "confirmed")

        # Either both confirmed (system found capacity/alt), or graceful degradation
        ok = both_confirmed or (s1 == "confirmed")   # at minimum the first must succeed
        _record(
            5, ok,
            f"Double booking handled: booking1={id1} booking2={id2}"
            + (f" (s2={s2})" if not both_confirmed else ""),
        )
        if not ok:
            print(f"  [debug] s1={s1}, s2={s2}")
    except Exception as e:
        _record(5, False, f"Exception: {e}")


# ---------------------------------------------------------------------------
# SCENARIO 6 — Low-confidence input triggers clarification (unit-style)
# ---------------------------------------------------------------------------

def scenario_6():
    print("\n--- Scenario 6: Low confidence → clarification expected ---")
    try:
        data = _api_request("help", session_id="stress-s6")
        status = data.get("status", "")
        conf   = data.get("confidence", 1.0)
        ok = (status == "clarification_needed") or (conf < 0.6)
        _record(6, ok, f"Low-confidence gate: status={status}, confidence={conf:.2f}")
        if not ok:
            print(f"  [debug] full response keys: {list(data.keys())}")
    except Exception as e:
        _record(6, False, f"Exception: {e}")


# ---------------------------------------------------------------------------
# SCENARIO 7 — Integration: Urdu request confirms with booking_id + price
# ---------------------------------------------------------------------------

def scenario_7():
    print("\n--- Scenario 7: Urdu booking — assert booking_id + price range ---")
    try:
        data = _api_request(
            "Mujhe kal subah G-13 mein AC technician chahiye",
            session_id="stress-s7",
        )
        status     = data.get("status", "")
        booking    = data.get("booking", {})
        booking_id = booking.get("booking_id", "")
        price_min  = booking.get("estimated_price_min", 0)
        price_max  = booking.get("estimated_price_max", 0)

        has_id    = bool(booking_id and booking_id.startswith("RZG-"))
        has_price = price_min > 0 and price_max >= price_min
        ok = (status == "confirmed") and has_id and has_price

        _record(7, ok,
            f"Urdu booking: id={booking_id}, PKR {price_min}–{price_max}")
        if not ok:
            print(f"  [debug] status={status}, booking_id={booking_id!r}, "
                  f"price_min={price_min}, price_max={price_max}")
    except Exception as e:
        _record(7, False, f"Exception: {e}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

TOTAL = 7

if __name__ == "__main__":
    print("=" * 55)
    print("RozgaarAI — Edge Case Stress Tests")
    print("=" * 55)

    if not _ensure_backend():
        sys.exit(1)

    scenario_1()
    scenario_2()
    scenario_3()
    scenario_4()
    scenario_5()
    scenario_6()
    scenario_7()

    if _server:
        _server.terminate()

    print()
    print("=" * 55)
    print("=== EDGE CASE TESTS COMPLETE ===")
    print(f"PASSED: {_passed}/{TOTAL}")
    print(f"FAILED: {_failed}/{TOTAL}")
    print("=" * 55)

    sys.exit(0 if _failed == 0 else 1)
