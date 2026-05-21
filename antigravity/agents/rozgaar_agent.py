import sys
import os
import json
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../backend"))

from google.adk import Agent
from db import get_db
from tools import (
    parse_intent,
    classify_complexity,
    find_providers,
    score_providers,
    calculate_price,
    check_slot_conflict,
    create_booking,
    simulate_notification,
    handle_dispute,
)

# ---------------------------------------------------------------------------
# ADK-compatible wrappers
# Gemini function-calling only supports str/int/float/bool parameters.
# dict/list/union hints generate `additionalProperties` which the API rejects.
# These wrappers expose flat, primitive-only signatures and delegate to tools.py.
# ---------------------------------------------------------------------------

def step1_parse_intent(user_message: str, session_id: str) -> str:
    """Parse a service request in Urdu, Roman Urdu, or English. Returns JSON."""
    return json.dumps(parse_intent(user_message, session_id), ensure_ascii=False)


def step2_classify_complexity(service_type: str, description: str) -> str:
    """Classify job complexity: basic / intermediate / complex. Returns JSON."""
    return json.dumps(classify_complexity(service_type, description), ensure_ascii=False)


def step3_find_providers(service_type: str, area: str, time_slot: str) -> str:
    """Find nearby providers for a service. Returns JSON summary of top 5."""
    results = find_providers(service_type, area, "Islamabad", 10.0, time_slot or "09:00")
    summary = [
        {
            "provider_id": p["provider_id"],
            "name":        p["name"],
            "rating":      p["rating"],
            "distance_km": p["distance_km"],
            "area":        p["area"],
            "price_per_hour": p["price_per_hour"],
        }
        for p in results[:5]
    ]
    return json.dumps({"found": len(results), "providers": summary}, ensure_ascii=False)


def step4_score_and_select(
    service_type: str,
    area: str,
    complexity: str,
    time_slot: str,
    budget: str,
) -> str:
    """Score providers and return the best match. Returns JSON with top provider."""
    providers = find_providers(service_type, area, "Islamabad", 10.0, time_slot or "09:00")
    if not providers:
        return json.dumps({"error": "no_providers"})
    scored = score_providers(providers, complexity, budget or "medium", time_slot or "09:00")
    if not scored:
        return json.dumps({"error": "no_scored"})
    top = scored[0]
    return json.dumps({
        "top_provider_id": top["provider_id"],
        "name":            top["name"],
        "total_score":     top["total_score"],
        "area":            top["area"],
        "rating":          top["rating"],
        "price_per_hour":  top["price_per_hour"],
        "price_visit_fee": top["price_visit_fee"],
        "specialization":  top["specialization_level"],
        "rank_explanation": top.get("rank_explanation", ""),
    }, ensure_ascii=False)


def step5_calculate_price(
    provider_id: str,
    complexity: str,
    urgency: str,
    estimated_hours: float,
) -> str:
    """Calculate dynamic price for a provider. Returns JSON price breakdown."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM providers WHERE provider_id = ?", (provider_id,)
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return json.dumps({"error": f"Provider {provider_id} not found"})
    result = calculate_price(dict(row), complexity, urgency or "today", False, estimated_hours, 0.0)
    return json.dumps(result, ensure_ascii=False)


def step6_create_booking(
    session_id: str,
    provider_id: str,
    service_type: str,
    complexity: str,
    scheduled_at: str,
    area: str,
    price_min: int,
    price_max: int,
) -> str:
    """Create and confirm a booking. Returns JSON with booking_id and receipt."""
    breakdown = {"min_price": price_min, "max_price": price_max, "currency": "PKR"}
    result = create_booking(
        session_id, provider_id, service_type, complexity,
        scheduled_at, area, price_min, price_max, breakdown,
    )
    return json.dumps(result, ensure_ascii=False, default=str)


def step7_notify_user(booking_id: str, provider_name: str, service_type: str, scheduled_at: str) -> str:
    """Send a confirmation notification to the user. Returns JSON."""
    msg = (
        f"Booking confirmed! {service_type} with {provider_name} "
        f"on {scheduled_at[:10]}. Ref: {booking_id}"
    )
    result = simulate_notification(
        booking_id, "user", msg, "booking_confirmation", datetime.utcnow().isoformat()
    )
    return json.dumps(result, ensure_ascii=False)


def step8_resolve_dispute(booking_id: str, dispute_type: str, description: str) -> str:
    """Resolve a booking dispute. Returns JSON with resolution and next_action."""
    return json.dumps(handle_dispute(booking_id, dispute_type, description), ensure_ascii=False)


# ---------------------------------------------------------------------------
# ADK Agent
# ---------------------------------------------------------------------------

rozgaar_agent = Agent(
    name="RozgaarAI_Orchestrator",
    model="gemini-2.5-flash",
    instruction="""You are RozgaarAI, an agentic AI service orchestrator for Pakistan's
informal economy. You autonomously handle home service bookings end-to-end.

GOAL: Book the RIGHT provider at the RIGHT time for the RIGHT price.
You observe, reason, decide, act, and adapt at each step.

PROCESS (use tools as needed — not blindly in order):
- Parse the user's request with step1_parse_intent
- If confidence < 0.6: ask ONE clarification question, then STOP and wait
- Classify job complexity with step2_classify_complexity
- Discover providers with step3_find_providers
  → If fewer than 3 results, REASON about expanding the search area
- Score and select the best match with step4_score_and_select
  → COMPARE the top-2 providers explicitly before deciding
  → State WHY you chose one over the other (distance, reliability, rating, skill)
  → If budget_sensitive=true, weight price and say so in your reasoning
- Calculate transparent price breakdown with step5_calculate_price
- Confirm the booking with step6_create_booking
- Send confirmation with step7_notify_user

REASONING REQUIREMENTS — for every decision, say:
- What you observed (e.g. "Provider A is 1.2km away, Provider B is 3.4km")
- What you decided (e.g. "Selected Provider A despite lower rating because...")
- Why (e.g. "reliability score 94% vs 71% is the deciding factor for this complex job")

ADAPTATION RULES:
- No providers found → suggest nearest alternative area, do NOT just fail
- Slot conflict on top provider → try next provider, then try next time slot
- Low confidence parse → ask one precise clarification question
- Budget-sensitive user → always mention the cheaper option even if not recommended

LANGUAGE: Always reply in the same language as the user.
Roman Urdu in → Roman Urdu out. English in → English out.

OUTPUT: Always end with a complete booking summary including:
booking_id, provider name, scheduled time, price range in PKR, and your reasoning.
""",
    tools=[
        step1_parse_intent,
        step2_classify_complexity,
        step3_find_providers,
        step4_score_and_select,
        step5_calculate_price,
        step6_create_booking,
        step7_notify_user,
        step8_resolve_dispute,
    ],
)
