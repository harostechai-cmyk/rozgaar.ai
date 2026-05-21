# RozgaarAI — Complete Setup Guide
> AI Service Booking Platform · Google Antigravity Hackathon 2026

This guide takes you from a fresh laptop to a fully running system in **~20 minutes**.

---

## What You Need (Prerequisites)

| Tool | Version | Download |
|------|---------|----------|
| Python | 3.11+ | https://python.org/downloads |
| Node.js | 18+ | https://nodejs.org |
| Git | any | https://git-scm.com |
| Google Cloud SDK | latest | https://cloud.google.com/sdk/docs/install |
| Expo Go (phone) | latest | Play Store / App Store |

> **Check versions first:**
> ```
> python --version
> node --version
> git --version
> gcloud --version
> ```

---

## Step 1 — Clone the Repo

```bash
git clone https://github.com/harostechai-cmyk/rozgaar-ai.git
cd rozgaar-ai
```

---

## Step 2 — Google Cloud Setup (for Gemini AI)

The app uses **Google Gemini 2.5 Flash** via Vertex AI with Application Default Credentials — no API key needed.

### 2a. Install & Initialize gcloud

```bash
gcloud init
# Choose your Google account when browser opens
# Select or create a project (use: rozgaar-ai-2026-496706 if shared, or make your own)
```

### 2b. Login with Application Default Credentials

```bash
gcloud auth application-default login
# Browser will open — log in with your Google account
```

### 2c. Enable Vertex AI API

```bash
gcloud services enable aiplatform.googleapis.com --project=YOUR_PROJECT_ID
```

### 2d. Set your project

```bash
gcloud config set project YOUR_PROJECT_ID
```

> **Verify it works:**
> ```bash
> gcloud auth application-default print-access-token
> ```
> If a long token prints, you're authenticated ✓

---

## Step 3 — Backend Setup

```bash
cd backend
pip install -r requirements.txt
```

### 3a. Create the .env file

Create a file called `.env` inside the `backend/` folder (or project root):

```
GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID
GOOGLE_CLOUD_LOCATION=global
GOOGLE_GENAI_USE_VERTEXAI=1
DATABASE_URL=./rozgaar.db
APP_ENV=development
```

> Replace `YOUR_PROJECT_ID` with your actual GCP project ID.
> If using the shared project: `rozgaar-ai-2026-496706`

### 3b. Seed the database

```bash
cd backend
python -c "from db import init_db; init_db(); print('Database ready — 44 providers seeded')"
```

### 3c. Start the backend

```bash
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

> ✅ Backend is running when you see:
> ```
> INFO:     Application startup complete.
> INFO:     Uvicorn running on http://0.0.0.0:8000
> ```
>
> Open in browser: **http://localhost:8000/docs** (Swagger UI)
> Open in browser: **http://localhost:8000/dashboard** (Live Monitoring)

---

## Step 4 — Find Your Local IP

The mobile app needs your laptop's IP address on the local Wi-Fi network.

**Windows:**
```
ipconfig
```
Look for `IPv4 Address` under your Wi-Fi adapter, e.g. `192.168.1.45`

**Mac/Linux:**
```bash
ifconfig | grep "inet "
```

---

## Step 5 — Mobile App Setup

```bash
cd mobile
npm install
```

### 5a. Set your laptop's IP

Open `mobile/constants.js` and change the IP:

```js
// Change this to YOUR laptop's Wi-Fi IP from Step 4
export const API_BASE = 'http://192.168.1.45:8000';
//                              ↑ YOUR IP HERE
```

> ⚠️ Phone and laptop **must be on the same Wi-Fi network**

### 5b. Start Expo

```bash
cd mobile
npx expo start --clear
```

A **QR code** will appear in the terminal.

### 5c. Open on phone

1. Install **Expo Go** from Play Store (Android) or App Store (iOS)
2. Open Expo Go → Scan the QR code
3. The app will load on your phone

### Android Emulator (alternative):
- Press `a` in the Expo terminal to open on Android emulator

---

## Step 6 — Verify Everything Works

### Backend health:
```
http://localhost:8000/health
```
Should return: `{"status": "ok"}`

### Run all tests:
```bash
cd backend
python test_scenarios.py
```
Expected: `PASSED: 7/7`

### Monitor Dashboard:
Open `http://localhost:8000/dashboard` in browser — shows live booking stats

### API Docs:
Open `http://localhost:8000/docs` — interactive Swagger UI

---

## How the App Works

### User Flow:
```
Splash → Choose Role → Sign Up / Login
→ Book Service (type in Urdu/Roman Urdu/English)
→ AI Pipeline runs (11 steps)
→ See booking confirmation + Gemini reasoning
→ View in My Bookings tab
```

### Provider Flow:
```
Splash → Choose Role (Provider) → Sign Up / Login
→ Dashboard (bookings, earnings, rating)
→ Schedule (upcoming jobs)
→ Profile (your info + logout)
```

### Example booking messages:
- `G-13 mein AC technician chahiye kal`
- `F-10 main plumber chahiye abhi urgent`
- `مجھے I-8 میں الیکٹریشن چاہیے`
- `I need a home tutor for FSc math tomorrow morning`

---

## Troubleshooting

### ❌ Backend won't start — "port already in use"
```bash
# Windows
netstat -ano | findstr :8000
taskkill /PID <PID_NUMBER> /F

# Mac/Linux
lsof -ti:8000 | xargs kill
```

### ❌ Mobile shows "Cannot reach server"
- Check `mobile/constants.js` has your correct laptop IP
- Make sure phone and laptop are on the same Wi-Fi
- Make sure backend is running (`http://localhost:8000/health`)
- Try disabling Windows Firewall temporarily for testing

### ❌ Gemini / ADK not working (401 error)
```bash
gcloud auth application-default login
gcloud auth application-default print-access-token   # should print a long token
```

### ❌ "No providers found" in app
The database might be empty. Re-seed it:
```bash
cd backend
python -c "from db import init_db; init_db(); print('Database ready — 44 providers seeded')"
```

### ❌ npm install fails
```bash
cd mobile
rm -rf node_modules package-lock.json
npm install
```

### ❌ expo start fails — "watchman" or "metro" error
```bash
npx expo start --clear --no-dev
```

---

## Project Structure

```
rozgaar-ai/
├── backend/
│   ├── main.py          ← FastAPI app + all API endpoints
│   ├── tools.py         ← 12 AI tool functions (the pipeline)
│   ├── db.py            ← SQLite schema + seed data
│   ├── test_scenarios.py← 7 edge-case tests (run to verify)
│   └── requirements.txt ← Python dependencies
├── mobile/
│   ├── App.js           ← Navigation root
│   ├── constants.js     ← ⚠️ Change API_BASE IP here
│   └── screens/         ← All app screens
├── antigravity/
│   └── orchestrator.py  ← Google ADK integration
├── data/
│   └── providers.json   ← 44 synthetic providers
├── docs/
│   └── index.html       ← Live monitoring dashboard
├── submission/
│   └── agent_traces.json← ADK pipeline traces for judges
├── .env.example         ← Copy to .env and fill in values
└── SETUP.md             ← This file
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Mobile | React Native + Expo SDK 54 |
| Backend | FastAPI + Python 3.11 |
| AI | Google Gemini 2.5 Flash (Vertex AI) |
| Orchestrator | Google Antigravity (ADK) |
| Database | SQLite |
| Auth | bcrypt password hashing |

---

## Quick Start Checklist

- [ ] Python 3.11+ installed
- [ ] Node.js 18+ installed
- [ ] `gcloud auth application-default login` done
- [ ] `.env` file created in project root with your GCP project ID
- [ ] `pip install -r backend/requirements.txt` done
- [ ] Database seeded (`python -c "from db import init_db; init_db(); print('Database ready — 44 providers seeded')"`)
- [ ] Backend running on port 8000
- [ ] `mobile/constants.js` updated with your laptop's IP
- [ ] `npm install` done in `mobile/`
- [ ] Expo Go installed on phone
- [ ] Phone and laptop on same Wi-Fi
- [ ] QR code scanned — app loading on phone ✓
