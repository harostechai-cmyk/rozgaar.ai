import json
import math
import os
from datetime import datetime, timedelta

from google import genai as genai_client

_gemini = None

def get_gemini():
    global _gemini
    if _gemini is None:
        # Primary: Vertex AI via Application Default Credentials (gcloud auth)
        # No API key needed — uses: gcloud auth application-default login
        try:
            _gemini = genai_client.Client(
                vertexai=True,
                project=os.getenv("GOOGLE_CLOUD_PROJECT", "rozgaar-ai-2026-496706"),
                location=os.getenv("GOOGLE_CLOUD_LOCATION", "global"),
            )
        except Exception:
            pass
    return _gemini

from db import (
    get_db,
    generate_booking_id,
    generate_notification_id,
    generate_dispute_id,
    generate_calendar_id,
)

# ---------------------------------------------------------------------------
# Geo / skill tables
# ---------------------------------------------------------------------------

ISLAMABAD_COORDS: dict[str, tuple[float, float]] = {
    "G-13":               (33.6844, 73.0479),
    "F-10":               (33.7201, 73.0318),
    "F-7":                (33.7288, 73.0563),
    "I-8":                (33.6701, 73.0715),
    "G-9":                (33.6958, 73.0462),
    "E-11":               (33.7388, 72.9985),
    "BAHRIA PHASE 1":     (33.5508, 73.1401),
    "BAHRIA PHASE 4":     (33.5255, 73.1740),
    "RAWALPINDI SADDAR":  (33.5971, 73.0558),
    "CHAKLALA":           (33.6172, 73.0940),
    "DEFAULT":            (33.6844, 73.0479),
}

SKILL_MATCH: dict[str, dict[str, float]] = {
    "basic":        {"junior": 1.0, "mid": 1.0, "senior": 1.0, "certified": 1.0},
    "intermediate": {"junior": 0.5, "mid": 1.0, "senior": 1.0, "certified": 1.0},
    "complex":      {"junior": 0.0, "mid": 0.6, "senior": 1.0, "certified": 1.0},
}

# ---------------------------------------------------------------------------
# TOOL 1 — parse_intent
# ---------------------------------------------------------------------------

def parse_intent(raw_text: str, session_id: str) -> dict:
    """Parse natural-language service request (Urdu / Roman Urdu / English)."""
    text_lower = raw_text.lower()

    urdu_chars = sum(1 for c in raw_text if "؀" <= c <= "ۿ")
    if urdu_chars > 5:
        language = "urdu"
    elif any(w in text_lower for w in
             ["kal", "subah", "chahiye", "wala", "mein", "aaj", "hai", "karo", "raat", "abhi"]):
        language = "roman_urdu"
    else:
        language = "english"

    SERVICE_KEYWORDS: dict[str, list[str]] = {
        "AC Technician":      ["ac", "air condition", "cooling", "gas refill", "ac wala", "aircon",
                               "inverter ac", "اے سی", "ائیر کنڈیشنر", "کولنگ"],
        "Electrician":        ["electric", "bijli", "wiring", "fan", "switch", "ups", "socket",
                               "electrician", "load", "الیکٹریشن", "بجلی", "وائرنگ", "الیکٹریک"],
        "Plumber":            ["plumb", "pipe", "tap", "pani", "leakage", "drainage", "tank",
                               "nala", "toilet", "پلمبر", "پائپ", "پانی", "ٹوٹی", "نالا"],
        "Carpenter":          ["carpenter", "wood", "furniture", "door", "cupboard", "badhhai",
                               "almari", "wardrobe", "بڑھئی", "لکڑی", "فرنیچر", "دروازہ"],
        "Home Painter":       ["paint", "painting", "rang", "painter", "wall", "colour",
                               "پینٹر", "رنگ", "پینٹنگ", "دیوار"],
        "Home Tutor":         ["tutor", "teacher", "ustaad", "math", "science", "english tutor",
                               "o-level", "a-level", "matric", "parhao",
                               "ٹیوٹر", "استاد", "پڑھانا", "پڑھائی", "ریاضی"],
        "Beautician (Home)":  ["beauty", "beautician", "facial", "waxing", "threading", "makeup",
                               "mehndi", "bridal", "salon",
                               "بیوٹیشن", "میک اپ", "مہندی", "فیشل"],
        "Driver (Part-time)": ["driver", "drive", "car", "airport", "school run", "chauffeur",
                               "gaari", "ڈرائیور", "گاڑی", "کار"],
        "House Cleaner":      ["clean", "safai", "sweep", "sofa wash", "carpet", "jhadu",
                               "deep clean", "صفائی", "جھاڑو", "کلینر", "صاف"],
        "Pest Control":       ["pest", "cockroach", "termite", "rat", "mouse", "spray",
                               "insect", "bug", "keera", "کیڑے", "چوہا", "تلچٹہ", "اسپرے"],
    }

    service_type = None
    for svc, keywords in SERVICE_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            service_type = svc
            break

    AREA_KEYWORDS: dict[str, list[str]] = {
        "G-13":              ["g-13", "g13", "g 13"],
        "G-11":              ["g-11", "g11", "g 11"],
        "G-10":              ["g-10", "g10", "g 10"],
        "G-9":               ["g-9",  "g9",  "g 9"],
        "G-8":               ["g-8",  "g8",  "g 8"],
        "F-10":              ["f-10", "f10", "f 10"],
        "F-8":               ["f-8",  "f8",  "f 8"],
        "F-7":               ["f-7",  "f7",  "f 7"],
        "F-6":               ["f-6",  "f6",  "f 6"],
        "I-8":               ["i-8",  "i8",  "i 8"],
        "I-10":              ["i-10", "i10", "i 10"],
        "E-11":              ["e-11", "e11", "e 11"],
        "D-12":              ["d-12", "d12", "d 12"],
        "Bahria Phase 1":    ["bahria phase 1", "bahria 1", "bp1"],
        "Bahria Phase 4":    ["bahria phase 4", "bahria 4", "bp4"],
        "Rawalpindi Saddar": ["saddar", "rawalpindi saddar", "rawalpindi"],
        "Chaklala":          ["chaklala"],
    }

    location_area = None
    for area, kws in AREA_KEYWORDS.items():
        if any(kw in text_lower for kw in kws):
            location_area = area
            break

    TIME_MAP = {
        "subah": "09:00", "morning": "09:00",
        "dopahar": "12:00", "afternoon": "14:00",
        "sham": "16:00", "evening": "17:00",
        "abhi": "now",   "now": "now",
    }
    time_slot = "09:00"
    for kw, slot in TIME_MAP.items():
        if kw in text_lower:
            time_slot = slot
            break

    is_tomorrow     = any(w in text_lower for w in ["kal", "tomorrow", "کل"])
    is_urgent       = any(w in text_lower for w in ["abhi", "now", "urgent", "jaldi", "foran", "ابھی", "جلدی", "فوری"])
    budget_sensitive = any(w in text_lower for w in
                           ["budget", "sasta", "cheap", "affordable", "zyada nahi", "kam paise",
                            "سستا", "بجٹ", "کم قیمت"])

    confidence = 1.0
    if service_type is None:
        confidence -= 0.5
    if location_area is None:
        confidence -= 0.3
    confidence = round(max(0.0, confidence), 2)

    needs_clarification = service_type is None or location_area is None
    clarification_question = None
    if service_type is None and location_area is None:
        clarification_question = "Aap kaunsi service chahte hain aur kahan? (e.g. G-13 mein AC technician)"
    elif service_type is None:
        clarification_question = "Kaunsi service chahiye? (e.g. plumber, electrician, AC technician)"
    elif location_area is None:
        clarification_question = "Aap ka area kaunsa hai? (e.g. G-13, F-10, I-8)"

    return {
        "session_id":             session_id,
        "service_type":           service_type,
        "location":               {"area": location_area, "city": "Islamabad"},
        "time":                   {"slot": time_slot, "is_tomorrow": is_tomorrow, "is_urgent": is_urgent},
        "budget_sensitive":       budget_sensitive,
        "language":               language,
        "confidence":             confidence,
        "needs_clarification":    needs_clarification,
        "clarification_question": clarification_question,
        "raw_input":              raw_text,
    }


# ---------------------------------------------------------------------------
# TOOL 2 — classify_complexity
# ---------------------------------------------------------------------------

def classify_complexity(service_type: str, description: str) -> dict:
    """Classify job as basic / intermediate / complex."""
    desc = description.lower()

    COMPLEX_KW: dict[str, list[str]] = {
        "AC Technician":      ["installation", "inverter", "smart ac", "complete overhaul", "central ac"],
        "Electrician":        ["solar", "rewiring", "load balancing", "generator", "3 phase", "complete wiring"],
        "Plumber":            ["installation", "complete bathroom", "underground", "sewerage", "boring"],
        "Carpenter":          ["custom", "full kitchen", "wardrobe build", "stairs", "full set"],
        "Home Painter":       ["full house", "exterior", "waterproof", "texture", "complete paint"],
        "Home Tutor":         ["a-level", "a level", "igcse", "ielts", "university", "competitive"],
        "Beautician (Home)":  ["bridal", "full package", "photo shoot", "event"],
        "Driver (Part-time)": ["daily", "full time", "monthly contract", "permanent"],
        "House Cleaner":      ["full house", "deep clean", "after party", "sofa carpet combo"],
        "Pest Control":       ["termite", "fumigation", "full treatment", "yearly contract"],
    }

    BASIC_KW: dict[str, list[str]] = {
        "AC Technician":      ["gas refill", "cleaning", "filter", "remote", "service"],
        "Electrician":        ["fan", "switch", "socket", "bulb", "tube light"],
        "Plumber":            ["tap", "leak", "drip", "blockage", "tap fix"],
        "Carpenter":          ["repair", "hinge", "lock", "touch up"],
        "Home Painter":       ["touch up", "one room", "single wall"],
        "Home Tutor":         ["primary", "class 1", "class 2", "class 3", "class 4", "class 5"],
        "Beautician (Home)":  ["threading", "facial", "waxing"],
        "Driver (Part-time)": ["airport drop", "one trip", "single ride"],
        "House Cleaner":      ["one room", "bathroom only", "kitchen only"],
        "Pest Control":       ["spray only", "cockroach spray", "one room"],
    }

    if any(kw in desc for kw in COMPLEX_KW.get(service_type, [])):
        complexity, multiplier = "complex", 1.6
    elif any(kw in desc for kw in BASIC_KW.get(service_type, [])):
        complexity, multiplier = "basic", 1.0
    else:
        complexity, multiplier = "intermediate", 1.3

    return {
        "service_type":     service_type,
        "complexity":       complexity,
        "price_multiplier": multiplier,
        "reasoning":        f"'{description[:60]}' → {complexity} ({service_type})",
    }


# ---------------------------------------------------------------------------
# TOOL 3 — geo_distance  (public haversine)
# ---------------------------------------------------------------------------

def geo_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Haversine distance in km, rounded to 2 decimal places."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlng / 2) ** 2)
    return round(R * 2 * math.asin(math.sqrt(a)), 2)


# ---------------------------------------------------------------------------
# TOOL 4 — find_providers
# ---------------------------------------------------------------------------

def find_providers(
    service_type: str,
    area: str,
    city: str = "Islamabad",
    radius_km: float = 10.0,
    requested_slot: str | None = None,
) -> list:
    """
    Return up to 10 providers within radius_km, sorted by distance_km ASC.
    Auto-expands to radius_km*2 if no results found at first pass.
    """
    key    = area.upper()
    origin = ISLAMABAD_COORDS.get(key, ISLAMABAD_COORDS["DEFAULT"])

    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM providers WHERE category = ?", (service_type,)
        ).fetchall()
    finally:
        conn.close()

    def _enrich(row) -> dict:
        dist  = geo_distance(origin[0], origin[1], row["lat"], row["lng"])
        slots = json.loads(row["availability_slots"] or "[]")
        return {
            **dict(row),
            "sub_categories":     json.loads(row["sub_categories"] or "[]"),
            "languages":          json.loads(row["languages"] or "[]"),
            "availability_slots": slots,
            "verified":           bool(row["verified"]),
            "distance_km":        dist,
            "slot_available":     (requested_slot in slots) if requested_slot else bool(slots),
            "capacity_available": row["current_bookings"] < row["capacity_per_day"],
            "distance_label": (
                "Very Close" if dist < 2 else
                "Nearby"     if dist < 5 else
                "Moderate"   if dist < 10 else "Far"
            ),
        }

    enriched = [_enrich(r) for r in rows]
    results  = [p for p in enriched if p["distance_km"] <= radius_km]

    if not results:
        results = [p for p in enriched if p["distance_km"] <= radius_km * 2]

    results.sort(key=lambda x: x["distance_km"])
    return results[:10]


# ---------------------------------------------------------------------------
# generate_reasoning  (used by score_providers)
# ---------------------------------------------------------------------------

def generate_reasoning(top: dict, runner_up: dict, complexity: str, requested_slot: str) -> str:
    """
    Generate provider selection reasoning.
    Tries real Gemini first; falls back to local rule-based narrative on any error.
    """
    client = get_gemini()
    if client:
        try:
            prompt = (
                f"You are RozgaarAI, a service booking AI for Pakistan.\n"
                f"Explain in 2-3 sentences (Roman Urdu + English mix) WHY this provider "
                f"was selected over the alternative. Be specific about the numbers.\n\n"
                f"Selected: {top['name']}\n"
                f"- Distance: {top['distance_km']}km\n"
                f"- Rating: {top['rating']}/5\n"
                f"- On-time: {int(top['on_time_score'] * 100)}%\n"
                f"- Cancellation rate: {int(top['cancellation_rate'] * 100)}%\n"
                f"- Last review: {top['last_review_days_ago']} days ago\n"
                f"- Specialization: {top['specialization_level']}\n"
                f"- Score: {top['total_score']}\n\n"
                f"Alternative: {runner_up['name']}\n"
                f"- Distance: {runner_up['distance_km']}km\n"
                f"- Rating: {runner_up['rating']}/5\n"
                f"- On-time: {int(runner_up['on_time_score'] * 100)}%\n"
                f"- Cancellation rate: {int(runner_up['cancellation_rate'] * 100)}%\n"
                f"- Last review: {runner_up['last_review_days_ago']} days ago\n"
                f"- Score: {runner_up['total_score']}\n\n"
                f"Job complexity: {complexity}\n"
                f"Requested slot: {requested_slot}"
            )
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            return response.text.strip()
        except Exception:
            pass

    # Local fallback — build reasons list
    reasons = []

    if top['distance_km'] < runner_up['distance_km']:
        reasons.append(
            f"Closer to you ({top['distance_km']}km vs "
            f"{runner_up['distance_km']}km — saves "
            f"{round((runner_up['distance_km'] - top['distance_km']) * 12)} min travel)"
        )

    if top['on_time_score'] > runner_up['on_time_score']:
        reasons.append(
            f"More reliable ({int(top['on_time_score'] * 100)}% on-time vs "
            f"{int(runner_up['on_time_score'] * 100)}%)"
        )

    if top['rating'] >= runner_up['rating']:
        reasons.append(
            f"Better rated ({top['rating']}/5, reviewed "
            f"{top['last_review_days_ago']} days ago vs "
            f"{runner_up['last_review_days_ago']} days ago)"
        )
    elif top['last_review_days_ago'] < runner_up['last_review_days_ago']:
        reasons.append(
            f"More recent reviews ({top['last_review_days_ago']} days ago) "
            f"despite lower rating — fresher reputation signal"
        )

    if top['cancellation_rate'] < runner_up['cancellation_rate']:
        reasons.append(
            f"Lower cancellation risk ({int(top['cancellation_rate'] * 100)}% "
            f"vs {int(runner_up['cancellation_rate'] * 100)}%)"
        )

    skill_scores = {
        'basic':        {'junior': 1.0, 'mid': 0.8, 'senior': 0.6, 'certified': 0.4},
        'intermediate': {'junior': 0.5, 'mid': 1.0, 'senior': 0.9, 'certified': 0.7},
        'complex':      {'junior': 0.2, 'mid': 0.6, 'senior': 1.0, 'certified': 1.0},
    }
    top_skill = skill_scores.get(complexity, {}).get(top['specialization_level'], 0.5)
    run_skill = skill_scores.get(complexity, {}).get(runner_up['specialization_level'], 0.5)
    if top_skill >= run_skill:
        reasons.append(
            f"Better skill match for {complexity} job "
            f"({top['specialization_level']} specialist)"
        )

    slots = top.get('availability_slots', [])
    if isinstance(slots, str):
        slots = json.loads(slots or '[]')
    if requested_slot in slots:
        reasons.append(f"Available at requested time ({requested_slot})")

    return (
        f"{top['name']} recommended over {runner_up['name']}: "
        + ", ".join(reasons[:3])
    )


# ---------------------------------------------------------------------------
# TOOL 5 — score_providers
# ---------------------------------------------------------------------------

def score_providers(
    providers: list,
    complexity: str = "intermediate",
    budget: str = "medium",
    requested_slot: str = "09:00",
) -> list:
    """
    Score providers on 8 factors, return top-3 sorted DESC by total_score.
    Each item has total_score (float) and score_breakdown (dict) at top level.

    budget: 'low' | 'medium' | 'high'
    """
    weights = {
        "distance":       0.25,
        "availability":   0.20,
        "rating":         0.15,
        "on_time":        0.15,
        "review_recency": 0.10,
        "skill_match":    0.10,
        "cancellation":   0.03,
        "capacity":       0.02,
    }

    budget_sensitive = budget == "low"
    scored = []

    for p in providers:
        if not p.get("capacity_available", True):
            continue

        d_score  = max(0.0, 1.0 - p.get("distance_km", 10.0) / 10.0)

        slots    = p.get("availability_slots", [])
        a_score  = 1.0 if requested_slot in slots else (0.5 if slots else 0.0)

        r_score  = p.get("rating", 0.0) / 5.0
        ot_score = p.get("on_time_score", 0.0)

        days_ago  = p.get("last_review_days_ago", 365)
        rr_score  = max(0.0, 1.0 - days_ago / 60.0)

        sk_map   = SKILL_MATCH.get(complexity, SKILL_MATCH["intermediate"])
        sk_score = sk_map.get(p.get("specialization_level", "mid"), 0.5)

        c_score  = 1.0 - p.get("cancellation_rate", 0.0)

        cap_ratio = p.get("current_bookings", 0) / max(p.get("capacity_per_day", 1), 1)
        cap_score = 1.0 - cap_ratio

        price_penalty = 1.0
        if budget_sensitive:
            ph = p.get("price_per_hour", 500)
            price_penalty = max(0.5, 1.0 - (ph - 400) / 1600)

        total = (
            weights["distance"]       * d_score
            + weights["availability"] * a_score
            + weights["rating"]       * r_score
            + weights["on_time"]      * ot_score
            + weights["review_recency"] * rr_score
            + weights["skill_match"]  * sk_score
            + weights["cancellation"] * c_score
            + weights["capacity"]     * cap_score
        ) * price_penalty

        scored.append({
            **p,
            "total_score": round(total, 3),
            "score_breakdown": {
                "distance_score":       round(d_score,  3),
                "availability_score":   round(a_score,  3),
                "rating_score":         round(r_score,  3),
                "on_time_score":        round(ot_score, 3),
                "review_recency_score": round(rr_score, 3),
                "skill_match_score":    round(sk_score, 3),
                "cancellation_score":   round(c_score,  3),
                "capacity_score":       round(cap_score,3),
            },
            "rank_explanation": (
                f"{p['name']} — {p['distance_km']} km, "
                f"rating {p['rating']}/5, on-time {int(p['on_time_score']*100)}%, "
                f"cancellation {int(p['cancellation_rate']*100)}%."
            ),
            "rank_explanation_ur": (
                f"{p['name']} — {p['distance_km']} km door, "
                f"rating {p['rating']}/5, on-time {int(p['on_time_score']*100)}%."
            ),
        })

    scored.sort(key=lambda x: x["total_score"], reverse=True)
    top3 = scored[:3]
    for i, p in enumerate(top3):
        p["rank"] = i + 1

    if len(top3) >= 2:
        top3[0]["rank_explanation"] = generate_reasoning(
            top3[0], top3[1], complexity, requested_slot
        )
        winner, runner_up = top3[0], top3[1]
        deciding_factors = []
        if winner["distance_km"] < runner_up["distance_km"]:
            deciding_factors.append(
                f"closer ({winner['distance_km']}km vs {runner_up['distance_km']}km)"
            )
        if winner["on_time_score"] > runner_up["on_time_score"]:
            deciding_factors.append(
                f"better on-time ({int(winner['on_time_score']*100)}% vs {int(runner_up['on_time_score']*100)}%)"
            )
        if winner["rating"] > runner_up["rating"]:
            deciding_factors.append(
                f"higher rating ({winner['rating']} vs {runner_up['rating']})"
            )
        if winner["cancellation_rate"] < runner_up["cancellation_rate"]:
            deciding_factors.append(
                f"lower cancellation ({int(winner['cancellation_rate']*100)}% vs {int(runner_up['cancellation_rate']*100)}%)"
            )
        top3[0]["decision_rationale"] = {
            "chose":            winner["name"],
            "over":             runner_up["name"],
            "score_gap":        round(winner["total_score"] - runner_up["total_score"], 3),
            "deciding_factors": deciding_factors[:3],
        }

    return top3


# ---------------------------------------------------------------------------
# TOOL 6 — calculate_price
# ---------------------------------------------------------------------------

def calculate_price(
    provider: dict,
    complexity: str,
    urgency: str,
    is_peak_season: bool,
    estimated_hours: int | float,
    loyalty_discount: float,
) -> dict:
    """
    Dynamic price breakdown.

    urgency: 'emergency' (+25%) | 'today' (+15%) | 'scheduled' (0%)
    loyalty_discount: 0.0 – 1.0 float
    """
    COMPLEXITY_MULT  = {"basic": 1.0, "intermediate": 1.3, "complex": 1.6}
    URGENCY_RATE_MAP = {"emergency": 0.25, "today": 0.15, "scheduled": 0.0}

    complexity_mult = COMPLEXITY_MULT.get(complexity, 1.3)
    urgency_rate    = URGENCY_RATE_MAP.get(urgency, 0.0)

    base_fee    = provider.get("price_visit_fee", 0)
    hourly_cost = provider.get("price_per_hour", 500) * estimated_hours

    subtotal  = (base_fee + hourly_cost) * complexity_mult
    subtotal += subtotal * urgency_rate
    subtotal += subtotal * (0.15 if is_peak_season else 0)

    final     = subtotal * (1 - loyalty_discount)
    min_price = int(final * 0.85)
    max_price = int(final * 1.15)

    return {
        "currency":             "PKR",
        "base_fee":             base_fee,
        "hourly_cost":          int(hourly_cost),
        "complexity_multiplier": complexity_mult,
        "urgency_surcharge_pct": int(urgency_rate * 100),
        "surge_pct":            15 if is_peak_season else 0,
        "loyalty_discount_pct": int(loyalty_discount * 100),
        "subtotal":             int(subtotal),
        "final_estimate":       int(final),
        "min_price":            min_price,
        "max_price":            max_price,
        "breakdown_text": (
            f"Base PKR {base_fee} + {estimated_hours}h × PKR {provider.get('price_per_hour', 500)}"
            f" → PKR {min_price}–{max_price} ({complexity}, {urgency})"
        ),
    }


# ---------------------------------------------------------------------------
# TOOL 7 — check_slot_conflict
# ---------------------------------------------------------------------------

def check_slot_conflict(
    provider_id: str,
    requested_slot: str,
    scheduled_date: str | None = None,
) -> dict:
    """Return whether a provider has a conflict for the requested slot."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT availability_slots, current_bookings, capacity_per_day FROM providers WHERE provider_id = ?",
            (provider_id,),
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return {"provider_id": provider_id, "has_conflict": True, "reason": "Provider not found"}

    slots       = json.loads(row["availability_slots"] or "[]")
    slot_free   = requested_slot in slots
    at_capacity = row["current_bookings"] >= row["capacity_per_day"]

    return {
        "provider_id":     provider_id,
        "requested_slot":  requested_slot,
        "slot_available":  slot_free,
        "at_capacity":     at_capacity,
        "has_conflict":    not slot_free or at_capacity,
        "available_slots": slots,
    }


# ---------------------------------------------------------------------------
# TOOL 8 — create_booking
# ---------------------------------------------------------------------------

def create_booking(
    session_id: str,
    provider_id: str,
    service_type: str,
    complexity: str,
    scheduled_at: str,
    user_location: str,
    estimated_price_min: int,
    estimated_price_max: int,
    price_breakdown: dict,
    agent_trace_id: str = "",
) -> dict:
    """Persist booking, increment provider counter, auto-generate receipt."""
    booking_id = generate_booking_id()
    created_at = datetime.utcnow().isoformat()

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO bookings (
                id, session_id, provider_id, service_type, complexity,
                scheduled_at, status, user_location,
                estimated_price_min, estimated_price_max,
                price_breakdown, agent_trace_id, created_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                booking_id, session_id, provider_id, service_type,
                complexity, scheduled_at, "confirmed", user_location,
                estimated_price_min, estimated_price_max,
                json.dumps(price_breakdown, ensure_ascii=False),
                agent_trace_id, created_at,
            ),
        )
        conn.execute(
            "UPDATE providers SET current_bookings = current_bookings + 1 WHERE provider_id = ?",
            (provider_id,),
        )
        conn.commit()
    finally:
        conn.close()

    receipt = generate_receipt(booking_id)

    return {
        "booking_id":  booking_id,
        "status":      "confirmed",
        "receipt_json": receipt,
        "created_at":  created_at,
    }


# ---------------------------------------------------------------------------
# TOOL 9 — generate_receipt  (fetches booking + provider from DB)
# ---------------------------------------------------------------------------

def generate_receipt(booking_id: str) -> dict:
    """Build and persist a booking confirmation receipt."""
    conn = get_db()
    try:
        booking  = conn.execute(
            "SELECT * FROM bookings WHERE id = ?", (booking_id,)
        ).fetchone()
        if not booking:
            return {"error": f"Booking {booking_id} not found"}

        provider = conn.execute(
            "SELECT * FROM providers WHERE provider_id = ?", (booking["provider_id"],)
        ).fetchone()
    finally:
        conn.close()

    price_breakdown = {}
    try:
        price_breakdown = json.loads(booking["price_breakdown"] or "{}")
    except (TypeError, ValueError):
        pass

    receipt = {
        "receipt_id":   f"RCPT-{booking_id}",
        "booking_id":   booking_id,
        "receipt_type": "BOOKING_CONFIRMATION",
        "status":       "CONFIRMED",
        "service_type": booking["service_type"],
        "complexity":   booking["complexity"],
        "provider": {
            "name":           provider["name"] if provider else "Unknown",
            "contact_masked": "+92-3XX-XXXXXXX",
            "area":           provider["area"] if provider else "",
            "rating":         provider["rating"] if provider else None,
            "specialization": provider["specialization_level"] if provider else None,
            "verified":       bool(provider["verified"]) if provider else False,
        },
        "scheduled_at":    booking["scheduled_at"],
        "user_location":   booking["user_location"],
        "estimated_price": {
            "min":      booking["estimated_price_min"],
            "max":      booking["estimated_price_max"],
            "currency": "PKR",
        },
        "price_breakdown": price_breakdown,
        "notes":           "Provider will arrive within ±15 minutes of scheduled time.",
        "helpline":        "0800-ROZGAAR (simulated)",
        "issued_at":       datetime.utcnow().isoformat(),
    }

    conn = get_db()
    try:
        conn.execute(
            "UPDATE bookings SET receipt_json = ? WHERE id = ?",
            (json.dumps(receipt, ensure_ascii=False), booking_id),
        )
        conn.commit()
    finally:
        conn.close()

    return receipt


# ---------------------------------------------------------------------------
# TOOL 10 — simulate_notification
# ---------------------------------------------------------------------------

def simulate_notification(
    booking_id: str,
    recipient_type: str,
    message: str,
    notification_type: str,
    scheduled_at: str,
) -> dict:
    """Log a simulated SMS/WhatsApp message to the notifications table."""
    notif_id  = generate_notification_id()
    timestamp = datetime.utcnow().isoformat()

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO notifications
                (id, booking_id, recipient_type, message,
                 notification_type, scheduled_at, status)
            VALUES (?, ?, ?, ?, ?, ?, 'simulated')
            """,
            (notif_id, booking_id, recipient_type, message, notification_type, scheduled_at),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "id":              notif_id,
        "status":          "simulated_delivered",
        "message_preview": message[:80],
        "timestamp":       timestamp,
        "note":            "MVP: logged only, not sent",
    }


# ---------------------------------------------------------------------------
# TOOL 11 — handle_dispute
# ---------------------------------------------------------------------------

def handle_dispute(
    booking_id: str,
    dispute_type: str,
    description: str,
) -> dict:
    """
    Resolve a dispute and log to DB.

    dispute_type: 'no_show' | 'cancellation' | 'quality_complaint' | 'price_disagreement'
    """
    RESOLUTIONS = {
        "no_show":           "Auto-rebooked with next-best provider. Original provider flagged.",
        "cancellation":      "Backup provider assigned. User notified. Provider penalty logged.",
        "quality_complaint": "Rating reduced 0.3 (simulated). 30% refund issued (simulated).",
        "price_disagreement":"Price breakdown re-sent. Alternative budget provider suggested.",
    }
    NEXT_ACTIONS = {
        "no_show":           "Monitor rebooking confirmation.",
        "cancellation":      "Await backup provider assignment.",
        "quality_complaint": "Refund processes in 3–5 business days.",
        "price_disagreement":"Review updated price breakdown.",
    }

    resolution  = RESOLUTIONS.get(
        dispute_type, f"Escalated to human support. Case ID: CASE-{booking_id}."
    )
    next_action = NEXT_ACTIONS.get(dispute_type, "Await human support callback.")

    dispute_id = generate_dispute_id()

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO disputes
                (id, booking_id, dispute_type, description, resolution, status)
            VALUES (?, ?, ?, ?, ?, 'resolved')
            """,
            (dispute_id, booking_id, dispute_type, description, resolution),
        )
        conn.commit()
    finally:
        conn.close()

    if dispute_type in ("no_show", "cancellation"):
        simulate_notification(
            booking_id=booking_id,
            recipient_type="user",
            message=resolution,
            notification_type="dispute_resolved",
            scheduled_at=datetime.utcnow().isoformat(),
        )

    return {
        "dispute_id":   dispute_id,
        "dispute_type": dispute_type,
        "resolution":   resolution,
        "status":       "resolved",
        "next_action":  next_action,
    }


# ---------------------------------------------------------------------------
# TOOL 12 — create_calendar_event
# ---------------------------------------------------------------------------

def create_calendar_event(
    booking_id:      str,
    provider_id:     str,
    service_type:    str,
    scheduled_at:    str,
    location:        str,
    estimated_hours: float = 2.0,
) -> dict:
    """Block the provider slot and simulate a user calendar invite."""
    event_id = generate_calendar_id()
    title    = f"{service_type} — {location}"

    start = datetime.fromisoformat(scheduled_at)
    end   = start + timedelta(hours=estimated_hours)

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO calendar_events
                (id, booking_id, provider_id, event_title,
                 start_time, end_time, location, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'scheduled')
            """,
            (event_id, booking_id, provider_id, title,
             start.isoformat(), end.isoformat(), location),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "event_id":   event_id,
        "title":      title,
        "start_time": start.isoformat(),
        "end_time":   end.isoformat(),
        "duration":   f"{int(estimated_hours)}h",
        "location":   location,
        "status":     "scheduled",
        "note":       "Provider slot blocked. User calendar invite simulated.",
    }
