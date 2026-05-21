# RozgaarAI — CLAUDE.md

AI service booking platform for Pakistan's informal economy (electricians, plumbers, AC techs, tutors, etc.).
Built for the #AISeekho2026 Google Antigravity Hackathon, Challenge 2.

---

## How to Run

### Backend
```bash
cd backend
pip install -r requirements.txt
# copy .env.example to .env and fill GEMINI_API_KEY + GOOGLE_CLOUD_PROJECT
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
# API docs: http://localhost:8000/docs
```

### Mobile
```bash
cd mobile
npm install
npx expo start
# Press 'a' for Android emulator, or scan QR with Expo Go
# API base is set in mobile/constants.js — update IP to your machine's LAN IP
```

### Verify IP matches
```bash
ipconfig   # find your Wi-Fi IPv4
# set API_BASE in mobile/constants.js to http://<your-ip>:8000
node -e "const c=require('fs').readFileSync('mobile/constants.js','utf8');console.log(c.includes('<your-ip>') ? 'PASS' : 'FAIL');"
```

---

## Project Structure

```
rozgaar-ai/
├── backend/
│   ├── main.py          # FastAPI app + all endpoints
│   ├── tools.py         # 12 agent tool functions (the pipeline)
│   ├── db.py            # SQLite schema, seed, DB helpers
│   ├── test_scenarios.py# 5 edge-case tests
│   ├── export_traces.py # Export agent_traces to submission/
│   └── requirements.txt # Python deps (must include google-genai)
├── antigravity/
│   ├── orchestrator.py  # ADK Runner + Vertex AI setup
│   └── agents/
│       └── rozgaar_agent.py
├── data/
│   └── providers.json   # 44 synthetic providers (10 categories, 10 areas)
├── mobile/
│   ├── App.js           # Root navigator (Splash→Role→Auth→Tabs)
│   ├── constants.js     # API_BASE — update to your LAN IP
│   ├── bookingsStore.js # Simple in-memory bookings store
│   └── screens/
│       ├── SplashScreen.js
│       ├── RoleScreen.js           # Choose User or Provider
│       ├── AuthScreen.js           # Login / Signup
│       ├── UserDashboardScreen.js  # Main booking tab (User)
│       ├── MyBookingsScreen.js     # Booking history (User)
│       ├── UserProfileScreen.js    # Profile + logout (User)
│       ├── BookingStatusScreen.js  # Live booking status
│       ├── BookingConfirmationScreen.js  # Receipt + agent trace
│       ├── ProviderHomeScreen.js   # Dashboard (Provider)
│       ├── ProviderScheduleScreen.js
│       ├── ProviderProfileScreen.js
│       ├── AgentTraceScreen.js     # Show pipeline steps
│       ├── DisputeDemoScreen.js
│       ├── FeedbackScreen.js
│       └── FlowScreen.js
├── submission/
│   └── agent_traces.json
├── docs/
│   └── README.md        # Full project docs
├── .env                 # Never commit — gitignored
└── .env.example         # Template
```

---

## Key Files

| File | Role |
|------|------|
| `backend/main.py` | All FastAPI endpoints. `POST /api/request` runs the full 11-step pipeline. |
| `backend/tools.py` | 12 tool functions called by the pipeline. Gemini call is in `generate_reasoning()`. |
| `backend/db.py` | SQLite schema (7 tables), seed from `providers.json`, all ID generators. |
| `mobile/App.js` | Navigation root. Controls Splash→Role→Auth→UserTabs or ProviderTabs flow. |
| `mobile/constants.js` | Single export: `API_BASE`. Change this when IP changes. |

---

## Agentic Pipeline (POST /api/request)

Steps run in order in `backend/main.py`:

1. `parse_intent` — detect language (Urdu/Roman Urdu/English), extract service + area + time slot, produce confidence score
2. `classify_complexity` — basic / intermediate / complex → price multiplier
3. `find_providers` — Haversine geo-search within radius; auto-expands to 20km if <3 results
4. `score_providers` — 8-factor weighted ranking (distance 25%, availability 20%, rating 15%, on_time 15%, review_recency 10%, skill_match 10%, cancellation 3%, capacity 2%), returns top-3
5. `generate_reasoning` — Gemini 2.5 Flash explains why top provider was chosen (falls back to local rule-based narrative)
6. `calculate_price` — PKR range with complexity/urgency/peak/loyalty multipliers
7. `check_slot_conflict` — slot + capacity check; swaps to next provider if conflict; negotiates alternate slot if all conflict
8. `create_booking` — INSERT to bookings table, increment provider counter, generate receipt
9. `create_calendar_event` — block provider slot, simulate user calendar invite
10. `agent_evaluation` — self-assess quality and risk factors
11. `simulate_notification` — user confirmation + provider alert + 1h-before reminder (all logged to DB, not actually sent)

Decision branches (adaptive):
- `confidence_check` — if 0.6–0.9 confidence, expand radius and force medium budget
- `radius_expanded` — auto-expand to 20km when providers are scarce
- `budget_adaptation` — re-rank with price weight 0.30 if user is budget-sensitive and price > PKR 3000
- `provider_swap` — swap to next best if slot conflict
- `slot_negotiation` — negotiate alternate time if all top providers conflict

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/api/categories` | All service categories |
| GET | `/api/providers` | List providers (filter: category, area, min_rating) |
| GET | `/api/providers/{id}` | Single provider detail |
| POST | `/api/request` | Full booking pipeline (add `?skip_adk=true` to bypass ADK) |
| POST | `/api/auth/signup` | Register user/provider |
| POST | `/api/auth/login` | Login with phone + password |
| POST | `/api/disputes` | File a dispute |
| POST | `/api/feedback` | Submit rating for a provider |
| GET | `/api/provider/{id}/dashboard` | Provider dashboard data |
| GET | `/api/calendar/{booking_id}` | Calendar event for a booking |
| GET | `/dashboard` | Serves docs/index.html (live ops dashboard) |

---

## Database Tables

- `providers` — 44 synthetic records seeded from `data/providers.json`
- `bookings` — ID format: `RZG-2026-NNNN`
- `agent_traces` — full pipeline step logs per session
- `notifications` — simulated SMS/WhatsApp confirmations
- `disputes` — dispute records with auto-resolution
- `calendar_events` — provider slot blocks
- `users` — phone + password auth (plaintext MVP — hash before production)

---

## Environment Variables (.env)

```
GEMINI_API_KEY=...          # OR use Vertex AI ADC (no key needed)
GOOGLE_CLOUD_PROJECT=...    # GCP project for Vertex AI
DATABASE_URL=./rozgaar.db   # relative to backend/; can be absolute
APP_ENV=development
```

If `GEMINI_API_KEY` is not set, `tools.py` tries Vertex AI via Application Default Credentials:
```bash
gcloud auth application-default login
gcloud config set project <your-project-id>
```

---

## Known Gaps (fix these)

1. **`BookingConfirmationScreen` not registered in `App.js`** — `HomeScreen.js` navigates to `'BookingConfirmation'` but it's missing from the Stack navigator. Import and register it.

2. **`google-genai` missing from `requirements.txt`** — `tools.py` imports `from google import genai`. Add `google-genai` to `requirements.txt`.

3. **Plaintext passwords** — `users` table stores raw passwords. Add `bcrypt` to `requirements.txt` and hash on signup, verify on login in `main.py`.

4. **`HomeScreen.js` is legacy** — `UserDashboardScreen.js` is the active booking tab. `HomeScreen.js` is not mounted in `App.js` but still exists. Verify `UserDashboardScreen` has full feature parity, then remove or repurpose `HomeScreen`.

5. **Stack screens not registered** — `AgentTraceScreen`, `DisputeDemoScreen`, `FeedbackScreen`, `FlowScreen` exist in `screens/` but are not imported or registered in `App.js`.

---

## Mobile Navigation Flow

```
SplashScreen
    └── RoleScreen (User | Provider)
            └── AuthScreen (Login / Signup)
                    ├── UserTabs
                    │     ├── Tab: Book      → UserDashboardScreen
                    │     ├── Tab: Bookings  → MyBookingsScreen
                    │     └── Tab: Profile   → UserProfileScreen
                    │           └── Stack: BookingStatus → BookingConfirmation
                    └── ProviderTabs
                          ├── Tab: Dashboard → ProviderHomeScreen
                          ├── Tab: Schedule  → ProviderScheduleScreen
                          └── Tab: Profile   → ProviderProfileScreen
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Mobile | React Native + Expo SDK 54, react-navigation v7 |
| Backend | FastAPI + Uvicorn, Python 3.11 |
| AI | Google Gemini 2.5 Flash via `google-genai` |
| Orchestrator | Google Antigravity (ADK) |
| Database | SQLite (MVP) → PostgreSQL on Cloud SQL (production) |
| Geo | Haversine formula (no external map API) |
| Notifications | Simulated only (Twilio / Jazz SMS for production) |

---

## Conventions

- All prices in PKR
- Booking IDs: `RZG-2026-NNNN`
- Notification IDs: `notif_<hex10>`
- Dispute IDs: `disp_<hex10>`
- Calendar IDs: `cal_<hex10>`
- User IDs: `usr_<hex10>`
- Trace IDs: `trace_<hex12>`
- Provider phone numbers always masked as `+92-3XX-XXXXXXX` in all responses
- User location stored as area name only (e.g. `G-13`), never raw GPS
- All mock data labelled SYNTHETIC — no real persons
