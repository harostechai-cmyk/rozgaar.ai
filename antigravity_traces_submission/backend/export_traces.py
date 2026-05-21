import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))
from db import get_db, init_db


def export_traces():
    init_db()

    conn = get_db()
    try:
        traces        = conn.execute("SELECT * FROM agent_traces  ORDER BY created_at").fetchall()
        bookings      = conn.execute("SELECT * FROM bookings       ORDER BY created_at").fetchall()
        notifications = conn.execute("SELECT * FROM notifications  ORDER BY created_at").fetchall()
        disputes      = conn.execute("SELECT * FROM disputes       ORDER BY created_at").fetchall()
    finally:
        conn.close()

    output = {
        "export_info": {
            "project":    "RozgaarAI",
            "challenge":  "Challenge 2 — AI Service Orchestrator",
            "team":       "RozgaarAI Team",
            "exported_at": datetime.utcnow().isoformat(),
            "note":       "SYNTHETIC DATA — no real persons or transactions",
        },
        "agent_traces": [
            {
                **dict(t),
                "steps": json.loads(t["steps"]) if t["steps"] else [],
            }
            for t in traces
        ],
        "bookings":      [dict(b) for b in bookings],
        "notifications": [dict(n) for n in notifications],
        "disputes":      [dict(d) for d in disputes],
        "summary": {
            "total_traces":        len(traces),
            "total_bookings":      len(bookings),
            "total_notifications": len(notifications),
            "total_disputes":      len(disputes),
        },
    }

    out_path = os.path.join(
        os.path.dirname(__file__), "..", "submission", "agent_traces.json",
    )
    out_path = os.path.normpath(out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print("EXPORT DONE")
    print(f"Traces:        {len(traces)}")
    print(f"Bookings:      {len(bookings)}")
    print(f"Notifications: {len(notifications)}")
    print(f"Disputes:      {len(disputes)}")
    print(f"File:          submission/agent_traces.json")
    return out_path


if __name__ == "__main__":
    export_traces()
