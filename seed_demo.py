"""
RozgaarAI — Demo Seed Script
=============================
Fires 10 realistic booking requests to pre-populate the dashboard
with real data before a demo or hackathon presentation.

Usage:
  python seed_demo.py                  # uses http://localhost:8000
  python seed_demo.py http://IP:8000   # custom backend URL
"""

import sys
import time
import json
import urllib.request
import urllib.error

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"

REQUESTS = [
    # Urdu / Roman Urdu / English mix — different services and areas
    {"message": "G-13 mein AC technician chahiye kal subah",           "session_id": "demo_seed_01"},
    {"message": "F-10 mein bijli ka masla hai abhi — urgent",          "session_id": "demo_seed_02"},
    {"message": "I need a plumber in I-8 today for a leaking pipe",     "session_id": "demo_seed_03"},
    {"message": "Bahria Phase 1 mein home tutor chahiye O-levels ke liye", "session_id": "demo_seed_04"},
    {"message": "F-7 mein painter chahiye — ek kamra paint karna hai", "session_id": "demo_seed_05"},
    {"message": "G-9 mein ghar ki safai chahiye kal dopahar",          "session_id": "demo_seed_06"},
    {"message": "I-8 mein pest control service chahiye — cockroach problem", "session_id": "demo_seed_07"},
    {"message": "E-11 mein carpenter chahiye almari ki repair ke liye", "session_id": "demo_seed_08"},
    {"message": "Chaklala mein driver chahiye airport drop ke liye kal subah", "session_id": "demo_seed_09"},
    {"message": "G-13 mein beautician chahiye bridal makeup ke liye",  "session_id": "demo_seed_10"},
]

def post(url, body):
    data = json.dumps(body).encode()
    req  = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())

def check_health():
    try:
        with urllib.request.urlopen(f"{BASE}/health", timeout=5) as r:
            return r.status == 200
    except Exception:
        return False

def main():
    print(f"\n{'='*60}")
    print("  RozgaarAI — Demo Seed Script")
    print(f"  Backend: {BASE}")
    print(f"{'='*60}\n")

    if not check_health():
        print("❌  Backend is not running!")
        print(f"    Start it: cd backend && uvicorn main:app --port 8000 --reload")
        sys.exit(1)

    print(f"✅  Backend is live. Firing {len(REQUESTS)} booking requests...\n")

    success = 0
    failed  = 0

    for i, req_body in enumerate(REQUESTS, 1):
        msg_short = req_body["message"][:55] + "…" if len(req_body["message"]) > 55 else req_body["message"]
        print(f"[{i:02d}/{len(REQUESTS)}] {msg_short}")

        try:
            data = post(f"{BASE}/api/request?skip_adk=true", req_body)
            status = data.get("status", "unknown")

            if status == "confirmed":
                bk = data.get("booking", {})
                print(f"         ✅  {bk.get('booking_id','—')} | "
                      f"{bk.get('provider',{}).get('name','—')} | "
                      f"PKR {bk.get('estimated_price_min','—')}–{bk.get('estimated_price_max','—')}")
                success += 1

            elif status == "clarification_needed":
                print(f"         🤔  Clarification needed: {data.get('clarification_question','')[:50]}")
                failed += 1

            elif status == "no_providers":
                print(f"         📍  No providers found")
                failed += 1

            else:
                print(f"         ⚠️   Status: {status}")
                failed += 1

        except urllib.error.URLError as e:
            print(f"         ❌  Network error: {e.reason}")
            failed += 1
        except Exception as e:
            print(f"         ❌  Error: {e}")
            failed += 1

        time.sleep(0.5)  # small delay between requests

    print(f"\n{'='*60}")
    print(f"  Done! {success} bookings confirmed, {failed} failed/skipped")
    print(f"  Dashboard: {BASE}/dashboard")
    print(f"{'='*60}\n")

if __name__ == "__main__":
    main()
