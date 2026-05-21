# RozgaarAI — Comprehensive Bug Report
**Date:** 2026-05-20  
**Codebase:** `E:\google\hatackon\rozgaar-ai`  
**Scope:** Full project — backend (Python/FastAPI), mobile (React Native/Expo), orchestrator (Google ADK)

---

## Summary

| Severity | Count |
|----------|-------|
| 🔴 CRITICAL | 2 |
| 🟠 HIGH | 5 |
| 🟡 MEDIUM | 8 |
| 🔵 LOW | 7 |
| **TOTAL** | **22** |

---

## 🔴 CRITICAL

---

### BUG-001 — `backend/main.py` is a 16-line stub; entire FastAPI app is missing

**File:** `backend/main.py`  
**Impact:** The backend **cannot run at all**. The file contains only import statements — no FastAPI app, no routes, no pipeline, nothing. The full application logic (all API endpoints, the 11-step pipeline, auth routes, dispute handling, etc.) described in `CLAUDE.md` is entirely absent from the file.

**What exists (lines 1–16):**
```python
import time, sys, os, json, uuid, concurrent.futures, bcrypt
from datetime import datetime, timedelta
from typing import Optional

try:
    sys.path.insert(0, ...)
    from orchestrator import run_pipeline_sync
    ADK_AVAILABLE = True
except Exception:
    ADK_AVAILABLE = False
```

**What's missing:** The `FastAPI()` app instance, all `@app.get` / `@app.post` route handlers, the full 11-step `POST /api/request` pipeline, `/api/auth/*`, `/api/disputes`, `/api/feedback`, `/api/providers`, `/health`, etc.

**Note:** `main_partial.py` exists locally but is identical to `main.py` (also 16 lines). Neither contains a working server. This file is also absent from Google Drive, which suggests it was never committed. The backend is not runnable in its current state.

**Fix:** Restore the full `main.py` from git history (`git log -- backend/main.py`) or reconstruct from `CLAUDE.md` specification.

---

### BUG-002 — Plaintext password storage

**File:** `backend/db.py`, line 125  
**Impact:** All user passwords are stored as plaintext text in the SQLite database. A database leak or direct file access exposes every user's password immediately.

**Code:**
```sql
password TEXT NOT NULL
```

**Context:** `bcrypt` is listed in `requirements.txt` and imported in `main.py`, but since `main.py` is a stub, there is no actual hashing on signup or verification on login — it never executes.

**Fix:** In the signup endpoint, hash with `bcrypt.hashpw(password.encode(), bcrypt.gensalt())`. On login, verify with `bcrypt.checkpw(password.encode(), stored_hash)`.

---

## 🟠 HIGH

---

### BUG-003 — Race condition in booking ID generation

**File:** `backend/db.py`, `generate_booking_id()`, lines ~212–229  
**Impact:** Under concurrent load, two requests executing the SELECT-then-increment sequence simultaneously can read the same last ID and produce duplicate `RZG-2026-XXXX` booking IDs. This corrupts the bookings table.

**Root cause:** The function does a `SELECT MAX(id)` then derives the next ID in Python, with no atomic lock between the two operations.

**Fix:** Use `INSERT ... RETURNING` with a `SERIAL`/`AUTOINCREMENT` column, or wrap the select+insert in a single transaction with `BEGIN EXCLUSIVE`. Alternatively, use `uuid4()` for booking IDs.

---

### BUG-004 — Provider flow has no Stack navigator

**File:** `mobile/App.js`, lines 181–189  
**Impact:** When a logged-in provider navigates to any screen that requires `navigation.navigate(...)` (e.g., booking details, dispute screens), the app crashes with "navigation is not defined" or silently does nothing, because `ProviderTabs` is rendered outside any `Stack.Navigator`.

**Code:**
```jsx
if (role === 'provider') {
  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <NavigationContainer>
        <ProviderTabs user={user} onLogout={handleLogout} />  {/* No Stack.Navigator */}
      </NavigationContainer>
    </GestureHandlerRootView>
  );
}
```

**Fix:** Wrap `ProviderTabs` in a `Stack.Navigator` (like the user flow), and register any provider-specific stack screens (e.g., booking detail, dispute) inside it.

---

### BUG-005 — Gemini / Vertex AI failures are silently swallowed

**File:** `backend/tools.py`, `get_gemini()`, lines 10–23  
**Impact:** If Vertex AI credentials are missing, the project ID is wrong, or the API is unavailable, `get_gemini()` catches the exception silently and returns `None`. Downstream, `generate_reasoning()` calls `get_gemini()` and checks `if client is None: ...` — but the silent failure means there is no log, no error, and the pipeline degrades to local rule-based reasoning without any indication to the developer or operator.

**Code:**
```python
try:
    _gemini = genai_client.Client(vertexai=True, ...)
except Exception:
    pass  # ← silent failure, no log
```

**Fix:** At minimum log the exception: `except Exception as e: logger.warning("Gemini init failed: %s", e)`. For production, surface this as a startup health check.

---

### BUG-006 — `SESSION_ID` is a module-level constant in `UserDashboardScreen`

**File:** `mobile/screens/UserDashboardScreen.js`, line 9  
**Impact:** Every booking made within a single app session shares the same `session_id`. The backend uses `session_id` to key agent traces in the `agent_traces` table. This means all bookings from one user overwrite or collide on the same trace record, making trace history per-booking meaningless.

**Code:**
```js
const SESSION_ID = 'sess_' + Date.now();  // Set once at module load, never regenerated
```

**Fix:** Generate a new session ID per booking request inside the `submit()` function: `const sessionId = 'sess_' + Date.now() + '_' + Math.random().toString(36).slice(2, 7);`

---

### BUG-007 — ADK/Gemini pipeline is permanently disabled from mobile

**File:** `mobile/screens/UserDashboardScreen.js`, line 52  
**Impact:** The mobile app always appends `?skip_adk=true` to every `/api/request` call. The entire Google Antigravity / ADK integration — the stated core of this hackathon submission — is never actually exercised from the mobile client. The feature exists in the backend but is unreachable.

**Code:**
```js
const res = await fetch(`${API_BASE}/api/request?skip_adk=true`, { ... });
```

**Fix:** Remove the hardcoded `?skip_adk=true`, or make it configurable via a dev toggle. The backend's `ADK_AVAILABLE` flag already handles the fallback if ADK is not set up.

---

## 🟡 MEDIUM

---

### BUG-008 — Inconsistent `SKILL_MATCH` scoring weights between pipeline and fallback

**File:** `backend/tools.py`  
**Impact:** When Gemini is unavailable, `generate_reasoning()` falls back to a rule-based narrative using a local `skill_scores` dict. The values in this fallback dict are different from the authoritative `SKILL_MATCH` dict defined at module level, meaning the narrative text describes a different scoring outcome than what `score_providers()` actually computed.

**`SKILL_MATCH` (line 51–55):**
```python
"complex": {"junior": 0.0, "mid": 0.6, "senior": 1.0, "certified": 1.0}
```

**`skill_scores` in `generate_reasoning()` fallback (~line 374–378):**
```python
"complex": {"junior": 0.2, "mid": 0.7, "senior": 1.0, "certified": 1.0}
```

**Fix:** Remove the duplicate dict. Import and reuse `SKILL_MATCH` inside `generate_reasoning()`.

---

### BUG-009 — No HTTP request timeouts anywhere in the mobile app

**Files:** `UserDashboardScreen.js` (line 52), `AuthScreen.js` (line 39, 80), `ProviderHomeScreen.js` (line 18, 30), `FeedbackScreen.js` (line 25), `DisputeDemoScreen.js` (line 59)  
**Impact:** All `fetch()` calls have no timeout. If the backend is unreachable or slow, the UI hangs in a loading state indefinitely with no way to cancel.

**Fix:** Wrap all fetch calls with `AbortController` and a timeout:
```js
const controller = new AbortController();
const id = setTimeout(() => controller.abort(), 15000);
const res = await fetch(url, { signal: controller.signal, ... });
clearTimeout(id);
```

---

### BUG-010 — `catch` blocks lose error details

**Files:** `UserDashboardScreen.js` (line 78), `AuthScreen.js` (line 57, 98), `FeedbackScreen.js` (line 37)  
**Impact:** Multiple `catch` blocks have no error parameter (`catch { ... }` instead of `catch (e) { ... }`). The actual network or parsing error is silently discarded, making debugging impossible. Users see a generic message with no actionable detail.

**Fix:** Always capture the error: `catch (e) { console.error('context:', e); Alert.alert('Error', e.message || 'Something went wrong'); }`

---

### BUG-011 — Provider dashboard looks up provider by partial name match

**File:** `mobile/screens/ProviderHomeScreen.js`, lines 21–23  
**Impact:** The provider's dashboard is found by matching `p.name.toLowerCase().includes(providerName.toLowerCase())`. If two providers have similar names (e.g. "Ahmed Khan" and "Ahmed Khan II"), the wrong dashboard data is loaded. Also, if the provider's registered name doesn't exactly match the `providers` table, the screen shows the generic "New Provider" welcome screen even for existing providers.

**Code:**
```js
const me = all.find(p =>
  providerName && p.name.toLowerCase().includes(providerName.toLowerCase())
);
```

**Fix:** Store and pass `provider_id` through the auth response and use `p.provider_id === user.provider_id` for the lookup.

---

### BUG-012 — `FeedbackScreen` shows "Thank you" even when submission fails

**File:** `mobile/screens/FeedbackScreen.js`, lines 24–44  
**Impact:** The `setSubmitted(true)` call is in the `finally` block, meaning it executes regardless of whether the API call succeeded or failed. A user who submits a rating while offline sees "Thank you! Provider rating updated." — but the rating was never saved.

**Code:**
```js
} catch {
  Alert.alert('Note', 'Rating saved locally. Backend not reachable.');
  setNewRating(rating);
} finally {
  setLoading(false);
  setSubmitted(true);  // ← fires even on error
}
```

**Fix:** Move `setSubmitted(true)` into the `try` block after a successful response, not the `finally` block.

---

### BUG-013 — `orchestrator.py` uses deprecated `asyncio.get_event_loop()` pattern

**File:** `antigravity/orchestrator.py`, lines 106–113  
**Impact:** In Python 3.10+, `asyncio.get_event_loop()` raises a `DeprecationWarning` (and in 3.12+, raises `RuntimeError`) when there is no running event loop in the current thread. The try/except fallback partially mitigates this, but the approach is fragile and will break on newer Python versions or in some async server contexts (e.g., if FastAPI ever calls this from an async route without `skip_adk=true`).

**Code:**
```python
try:
    loop = asyncio.get_event_loop()
    if loop.is_closed():
        raise RuntimeError("closed")
except RuntimeError:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
```

**Fix:** Use `asyncio.new_event_loop()` directly, or use `asyncio.run()` which is the correct modern idiom:
```python
return asyncio.run(run_adk_pipeline(session_id, user_message))
```

---

### BUG-014 — `MyBookingsScreen` uses array index as React key

**File:** `mobile/screens/MyBookingsScreen.js`, line 42  
**Impact:** Using `key={i}` (array index) for booking cards instead of a stable unique ID causes React Native to incorrectly reuse DOM nodes when the list changes (new bookings added, bookings reordered). This can cause stale UI state, where a newly added booking displays data from a previously rendered card.

**Code:**
```jsx
{bookings.map((b, i) => (
  <TouchableOpacity key={i} style={s.card} ...>
```

**Fix:** Use `key={b.id}` or `key={b.booking_id}` — the booking ID is already displayed on line 45.

---

### BUG-015 — `AuthScreen` "Forgot Password" calls a non-existent endpoint

**File:** `mobile/screens/AuthScreen.js`, line 80  
**Impact:** The "Forgot Password" feature sends a `POST` to `/api/auth/reset-password`. This endpoint is not defined in the `CLAUDE.md` API spec, and since `main.py` is a stub, it certainly doesn't exist. Every password reset attempt will return a 404 or connection error.

**Code:**
```js
const res = await fetch(`${API_BASE}/api/auth/reset-password`, { method: 'POST', ... });
```

**Fix:** Either implement `/api/auth/reset-password` in `main.py`, or remove the "Forgot Password" UI until the endpoint exists.

---

## 🔵 LOW

---

### BUG-016 — `provider.contact` always shows hardcoded fallback

**File:** `mobile/screens/BookingConfirmationScreen.js`, line 107  
**Impact:** The booking receipt always shows `+92-3XX-XXXXXXX` because `provider.contact` is never included in the API response — the backend intentionally masks contact info per `CLAUDE.md` conventions. The fallback placeholder is never replaced by a real value.

**Fix:** Either remove the "Contact" row from the UI (since contacts are masked by design), or add a "Contact via app" button that triggers the notification flow.

---

### BUG-017 — `int(estimated_hours)` truncates fractional hours

**File:** `backend/tools.py`, `generate_calendar_event()` (inside `create_booking`)  
**Impact:** A 1.5-hour job is stored as a 1-hour calendar block. The `timedelta` calculation loses the 30-minute remainder, causing the provider's slot to be freed 30 minutes early and enabling conflicting bookings.

**Fix:** Use `timedelta(hours=estimated_hours)` directly without the `int()` conversion.

---

### BUG-018 — `test_scenarios.py` header says "5 scenarios" but implements 7

**File:** `backend/test_scenarios.py`, line 8 and `TOTAL = 7` on line 278  
**Impact:** Minor documentation inconsistency. The file docstring says "5 scenarios required by judges" but actually runs 7 scenarios and tracks `TOTAL = 7`. If a judge counts only 5 as required, scenarios 6 and 7 may go unnoticed.

**Fix:** Update the docstring to reflect 7 scenarios, or clarify which 5 are the required ones.

---

### BUG-019 — `HomeScreen.js` legacy file still exists in `screens/`

**File:** `mobile/screens/HomeScreen.js`  
**Impact:** The file is not imported or mounted anywhere in `App.js`, but its continued presence is a source of confusion — a developer might edit it thinking it's the active booking screen, when `UserDashboardScreen.js` is the actual active component.

**Fix:** Delete `HomeScreen.js`, or add a clearly visible `// DEPRECATED` comment at the top.

---

### BUG-020 — `BookingStatusScreen` step animations are never cleaned up on unmount

**File:** `mobile/screens/BookingStatusScreen.js`, lines 46–50  
**Impact:** Four `setTimeout` calls fire sequentially to reveal pipeline steps. If the user navigates away before all timers fire, the timers still attempt to call `setVisibleCount` on an unmounted component, producing a React Native warning and a potential memory leak in development mode.

**Code:**
```js
useEffect(() => {
  STEPS.forEach((_, i) => {
    setTimeout(() => setVisibleCount(c => Math.max(c, i + 1)), i * 400 + 300);
    // ← no cleanup, no refs stored
  });
}, []);
```

**Fix:** Store timer IDs and clear them in the `useEffect` cleanup:
```js
useEffect(() => {
  const ids = STEPS.map((_, i) =>
    setTimeout(() => setVisibleCount(c => Math.max(c, i + 1)), i * 400 + 300)
  );
  return () => ids.forEach(clearTimeout);
}, []);
```

---

### BUG-021 — `UserProfileScreen` "Member Since" shows current month, not actual join date

**File:** `mobile/screens/UserProfileScreen.js`, line 10  
**Impact:** The "Member Since" stat always shows the current date (`new Date()`), not the user's actual account creation date. Every user appears to have just joined today, regardless of when they registered.

**Code:**
```js
const memberSince = new Date().toLocaleDateString('en-PK', { month: 'long', year: 'numeric' });
```

**Fix:** Use `user?.created_at` if the backend returns it, with a fallback to today only if it's missing.

---

### BUG-022 — `ProviderHomeScreen` has an unhandled null-data state after fetch error

**File:** `mobile/screens/ProviderHomeScreen.js`, lines 16–38  
**Impact:** If the fetch in `load()` throws (line 16–37), the `catch` block logs the error and falls through. `setLoading(false)` and `setRefreshing(false)` are called in `finally`, but `data` remains `null` and `isNew` remains `false`. This causes the component to fall through to the `const { provider: p, ... } = data` destructure at line 103, throwing `TypeError: Cannot destructure property 'provider' of null`.

**Fix:** Add an error state: `const [error, setError] = useState(null)` and render an error UI when the fetch fails. Set `setError(e)` in the catch block and check for it before destructuring `data`.

---

## Additional Notes

- **`backend/main.py` (BUG-001) blocks everything else.** No other bug can be validated or fixed until the main application file is restored.
- **Security (BUG-002) should be addressed before any real user data is collected.** The CLAUDE.md notes acknowledge this as "plaintext MVP — hash before production."
- The `google-genai` package **is** in `requirements.txt` (confirmed — line 7). A previously noted missing-dependency concern does not apply.
- All 22 bugs above were found by static code review only. Dynamic testing (running the app) would likely surface additional runtime issues, particularly around the missing `main.py`.

---

*Generated by static code analysis on 2026-05-20.*
