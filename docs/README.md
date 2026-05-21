# RozgaarAI — AI Service Orchestrator for Pakistan's Informal Economy

> **Submission for: Google Antigravity Hackathon #AISeekho2026 — Challenge 2**
> Team: HarosTech AI | Lead: Osama

---

## Problem Statement

Pakistan's informal economy — electricians, plumbers, AC technicians, tutors, beauticians — operates through WhatsApp messages and phone calls. Users struggle to find reliable providers quickly, availability is unknown, and there is no intelligent matching or automation.

**RozgaarAI** solves this with an end-to-end Agentic AI system powered by Google Antigravity (ADK) + Gemini 2.5 Flash.

---

## System Architecture

```
User (Mobile App — React Native/Expo)
        │
        ▼
FastAPI Backend (Python 3.11)
        │
        ├── Google Antigravity ADK Runner
        │         └── RozgaarAI_Orchestrator Agent (Gemini 2.5 Flash)
        │                   └── 8 ADK Tool Functions
        │
        ├── 11-Step Agentic Pipeline (fallback)
        │         ├── parse_intent       → Urdu/Roman Urdu/English NLP
        │         ├── classify_complexity → price multiplier
        │         ├── find_providers     → Haversine geo-search
        │         ├── score_providers    → 8-factor weighted ranking
        │         ├── generate_reasoning → Gemini 2.5 Flash explanation
        │         ├── calculate_price    → PKR dynamic pricing
        │         ├── check_slot_conflict → availability + swap logic
        │         ├── create_booking     → SQLite INSERT + receipt
        │         ├── create_calendar_event → slot blocking
        │         ├── agent_evaluation   → self-assessment
        │         └── simulate_notification → SMS/WhatsApp simulation
        │
        └── SQLite Database (8 tables)
                  ├── providers (44 synthetic records)
                  ├── bookings
                  ├── agent_traces
                  ├── notifications
                  ├── disputes
                  ├── calendar_events
                  ├── categories
                  └── users
```

---

## How Google Antigravity Is Used

Google Antigravity (ADK) is the **core orchestration layer** of RozgaarAI:

| Component | Antigravity Usage |
|-----------|------------------|
| `antigravity/orchestrator.py` | ADK `Runner` + `InMemorySessionService` manages the full agent session |
| `antigravity/agents/rozgaar_agent.py` | ADK `Agent` with Gemini 2.5 Flash model — 8 registered tool functions |
| Agent Tools | `step1_parse_intent` → `step8_resolve_dispute` — all ADK-wrapped |
| Trace Logging | Every ADK event (tool_call, tool_response, reasoning) persisted to `agent_traces` DB |
| Fallback Pipeline | If ADK unavailable, 11-step procedural pipeline runs identically |

The Antigravity agent handles:
- **Multi-step reasoning**: intent → complexity → geo-search → scoring → booking
- **Tool execution**: calling 8 tool functions with structured inputs/outputs
- **Decision tracing**: every decision logged with latency, input, output
- **Adaptive branches**: confidence check, radius expansion, budget adaptation, provider swap, slot negotiation

---

## Agentic Pipeline — 11 Steps

| Step | Tool | What Happens |
|------|------|-------------|
| 1 | `parse_intent` | Detects language (Urdu/Roman Urdu/English), extracts service + area + time + urgency, confidence score |
| 2 | `classify_complexity` | Basic/Intermediate/Complex → price multiplier (1.0×/1.3×/1.6×) |
| 3 | `find_providers` | Haversine geo-search, auto-expands radius if <3 results found |
| 4 | `score_providers` | 8-factor weighted ranking: distance 25%, availability 20%, rating 15%, on-time 15%, review_recency 10%, skill_match 10%, cancellation 3%, capacity 2% |
| 5 | `generate_reasoning` | **Gemini 2.5 Flash** explains WHY top provider was chosen (falls back to rule-based) |
| 6 | `calculate_price` | PKR range with complexity/urgency/peak/loyalty multipliers |
| 7 | `check_slot_conflict` | Slot + capacity check; swaps to next provider if conflict |
| 8 | `create_booking` | INSERT to bookings table, booking ID `RZG-2026-XXXX`, receipt generated |
| 9 | `create_calendar_event` | Provider slot blocked, user invite simulated |
| 10 | `agent_evaluation` | Self-assessment of quality and risk |
| 11 | `simulate_notification` | User confirmation + provider alert + 1h reminder (logged, not sent) |

### Adaptive Decision Branches

- **confidence_check** — if 0.6–0.9 confidence, expand radius + force medium budget
- **radius_expanded** — auto-expand to 20km when providers scarce
- **budget_adaptation** — re-rank with price weight 0.30 if budget-sensitive + price > PKR 3000
- **provider_swap** — swap to next best if slot conflict
- **slot_negotiation** — negotiate alternate time if all top providers conflict

---

## Multilingual Support

| Language | Example Input |
|----------|--------------|
| Urdu (script) | "مجھے G-13 میں AC ٹیکنیشن چاہیے کل صبح" |
| Roman Urdu | "mujhe G-13 mein AC technician chahiye kal subah" |
| English | "I need an AC technician in G-13 tomorrow morning" |
| Code-switching | "kal subah G-13 mein AC wala chahiye, budget kam ho" |

---

## APIs & Tools Used

| Tool/API | Purpose |
|----------|---------|
| Google Antigravity ADK | Core agent orchestration |
| Gemini 2.5 Flash (Vertex AI) | Provider reasoning + natural language generation |
| Haversine Formula | Geo-distance calculation (no external map API needed) |
| FastAPI + Uvicorn | REST API server |
| SQLite | Booking, trace, and provider database |
| React Native + Expo SDK 54 | Cross-platform mobile app |
| react-navigation v7 | Mobile navigation |
| bcrypt | Password hashing |

---

## Action Simulation (Critical Requirement — Fully Met)

RozgaarAI simulates the complete booking lifecycle:

1. **Booking Confirmation** — `RZG-2026-XXXX` booking ID created, receipt generated, stored in DB
2. **Provider Assignment** — provider's `current_bookings` counter incremented, slot marked unavailable
3. **Calendar Event** — provider slot blocked in `calendar_events` table
4. **Notifications** — user confirmation + provider alert + 1h-before reminder inserted to `notifications` table (status: `simulated`)
5. **Dispute Handling** — 4 dispute types with auto-resolution logic
6. **Feedback Loop** — rating submitted updates provider's `rating` and `reviews_count`

---

## Provider Dataset

- **44 synthetic providers** across 10 categories and 10 Islamabad/Rawalpindi areas
- Categories: AC Technician, Electrician, Plumber, Carpenter, Home Tutor, House Cleaner, Beautician, Home Painter, Pest Control, Driver
- Areas: G-13, G-9, F-10, F-7, E-11, I-8, Bahria Phase 1, Bahria Phase 4, Chaklala, Rawalpindi Saddar
- All data clearly labeled **SYNTHETIC** — no real personal information

---

## Mobile App Screens

| Screen | Purpose |
|--------|---------|
| SplashScreen | Animated logo intro |
| RoleScreen | User or Provider selection |
| AuthScreen | Login / Signup / Reset password |
| UserDashboardScreen | Natural language booking input |
| BookingConfirmationScreen | Full receipt + Gemini reasoning |
| AgentTraceScreen | Full pipeline step visualization |
| BookingStatusScreen | Live 4-step pipeline animation |
| FlowScreen | Message journey visualization |
| MyBookingsScreen | Booking history |
| FeedbackScreen | 5-star rating |
| DisputeDemoScreen | Dispute simulation |
| ProviderHomeScreen | Provider dashboard |
| ProviderScheduleScreen | Provider timeline |
| ProviderProfileScreen | Provider profile |

---

## Setup Instructions

### Backend
```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# Fill GEMINI_API_KEY or use: gcloud auth application-default login
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
# Dashboard: http://localhost:8000/dashboard
# API Docs:  http://localhost:8000/docs
```

### Mobile
```bash
cd mobile
npm install
# Update API_BASE in constants.js to your LAN IP
npx expo start
# Press 'a' for Android emulator, or scan QR with Expo Go
```

### Environment Variables
```
GEMINI_API_KEY=...          # Or use Vertex AI ADC
GOOGLE_CLOUD_PROJECT=...    # GCP project ID
DATABASE_URL=./rozgaar.db
APP_ENV=development
```

---

## Assumptions & Limitations

1. **Mock Data** — 44 synthetic providers used; no real provider data
2. **Simulated Notifications** — SMS/WhatsApp not actually sent; logged to DB only
3. **Haversine Geo** — No Google Maps API; Haversine formula with hardcoded sector coordinates
4. **SQLite MVP** — Production would use Cloud SQL (PostgreSQL)
5. **No Live GPS** — User location stored as area name only (e.g. `G-13`)
6. **Passwords** — bcrypt hashed (MVP); production would add OTP/JWT

---

## Agent Trace Sample

```json
{
  "session_id": "trace_abc123",
  "user_message": "mujhe G-13 mein AC technician chahiye kal subah",
  "language_detected": "roman_urdu",
  "total_steps": 11,
  "adaptive_branches_triggered": ["confidence_check"],
  "latency_ms": 2340,
  "status": "confirmed",
  "booking_id": "RZG-2026-0042"
}
```

Full traces available in `submission/agent_traces.json`.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Mobile | React Native + Expo SDK 54 |
| Backend | FastAPI + Uvicorn, Python 3.11 |
| AI Core | Google Gemini 2.5 Flash (Vertex AI) |
| Orchestrator | **Google Antigravity (ADK)** |
| Database | SQLite → PostgreSQL (production) |
| Geo | Haversine formula |
| Auth | bcrypt password hashing |

---

*All provider data is SYNTHETIC. No real personal information used.*
*Built for #AISeekho2026 Google Antigravity Hackathon — Challenge 2*
