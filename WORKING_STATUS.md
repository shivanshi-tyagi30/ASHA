# Asha implementation and verification status

This review applies to `codex/asha-workflow-fixes`, based on upstream `18e1307`. It preserves the existing page dimensions, grids, spacing, breakpoints, and navigation layout. No deployment or merge into `main` was performed.

## Verified

| Check | Outcome |
| --- | --- |
| Backend regression suite | 33 tests passed using disposable SQLite databases |
| TypeScript and Vite production build | Passed |
| Frontend lint | Completed with warnings; primarily unused imports and hook dependencies |
| Browser page loads | All eight pages loaded at 390, 768, and 1440 CSS pixels; no uncaught JavaScript errors |
| Phone and desktop overflow | No horizontal overflow in tested pages at 390 or 1440 pixels |
| Full Neha workflow | One ₹850 order; ₹300 advance and corrected ₹200 payment; ₹350 due; ₹150 materials; 3 hours; ₹700 after materials |
| Reload recovery | Draft, session, editable fields, and pending request restored within the same browser tab |
| Lost confirmation response | Backend committed, browser response was deliberately dropped; reload and retry produced exactly one order |
| Reduced motion | Page entrance animation disabled with reduced-motion preference |
| Historical reuse | Past Diwali measurements reused even after current measurements change |
| Payment retry | Same payment key returned the original payment without reducing dues twice |

Browser tests use typed text, not real microphone audio. Page-load checks establish rendering and API access, not exhaustive validation of every form and interaction. Python currently reports existing Pydantic/datetime deprecations.

## Fixes made

- Corrected today, tomorrow, and day-after-tomorrow resolution; delivery queries now respect the requested India-calendar day without substituting unrelated deliveries.
- Deferred new-customer creation until confirmation. Cancelling a draft no longer leaves a customer behind.
- Added a separate action ID for each order in the same conversation.
- Added persisted request receipts and browser request IDs for sequential replay. Voice commands are serialized within the supported single-process demo.
- Added local draft recovery and an explicit retry action. The exact failed request is retained before network submission; unrelated submissions are blocked until it is resolved.
- Kept edited amounts after leaving edit mode; restricted editable payload fields and validated non-negative amounts and excessive advances.
- Removed automatic sending from microphone end events. Browser dictation fills the input for review and explicit Send.
- Stopped playback before new voice input; disposed recognition/playback when leaving the assistant; selected the requested browser speech locale.
- Removed arbitrary order selection for ambiguous payments/completion; use confirmed conversation context or ask which order.
- Asked for missing prices, labour hours, material costs, payment amounts, and expense amounts instead of inventing defaults. Price ranges require a single agreed amount.
- Preserved small/zero/fractional money amounts, excluded hours/quantities from amount extraction, and used decimal rounding for integer paise.
- Corrected payment/cost/labour fields according to the pending action when processing verbal corrections.
- Excluded pending orders from historical category hourly-earnings comparisons.
- Made invalid server transcription audio return a failure status; declared its missing SpeechRecognition dependency. This server fallback is not wired into the frontend microphone flow.
- Prevented automatic reseeding of an existing database after a user explicitly clears it.
- Isolated automated tests from the development database.
- Used same-origin API requests, retained browser hash navigation/history, and cleared stored drafts after explicit demo reset/data clear.
- Applied shared motion timing, removed bouncing and `transition-all`, added reduced-motion handling, rendered basic message formatting safely, and bundled Inter locally.
- Removed fabricated confidence scores; the deterministic parser returns `null` rather than a purported recognition confidence.

## Remaining gaps

| Area | Current limitation |
| --- | --- |
| Original layout | Horizontal overflow exists at the tested 768-pixel width. Kept unchanged per the user's layout constraint. |
| Mobile navigation | The original five-tab mobile navigation does not expose every page. Kept unchanged; other pages can be loaded through their hash routes. |
| AI reasoning | Conversation is still a keyword/rule-based demo. No GPT-backed intent reasoning is connected; an OpenAI key was not set in the checked runtime. |
| Reply languages | Hindi/Hinglish input normalization and browser mic locale exist. Arbitrary English/Hindi/Hinglish reply-language selection is not implemented; many replies remain Hinglish. |
| Voice | Actual Wispr dictation, browser microphone behavior, noisy speech, accents, and mobile playback need real-device validation. Browser synthesis is used; Google Cloud TTS is not implemented. |
| Reminder commands | Structured reminders and delivery reminders exist. Arbitrary spoken reminder creation/time clarification and spoken order rescheduling/cancellation are not complete. |
| Estimates | Capacity planning still uses simplified availability and historical/default assumptions; it is not a validated calendar scheduler or demand predictor. |
| Reliability scope | Request replay is for an isolated single-process demo. Multiple server workers and a hard crash between an engine commit and response-receipt commit are not covered by the replay guarantee. |
| Recovery scope | Browser session storage survives reloads in the same tab, not closing the tab, clearing storage, or changing devices. |
| Exact visual match | Wispr Flow reference recordings/assets have not been compared. Animation values are ASHA defaults, not verified Wispr measurements. |
| Accessibility | Full screen-reader, modal focus, keyboard, and touch-target auditing remains outstanding. |

## Run locally

From the repository root, install `backend/requirements.txt` in a Python virtual environment, then start:

```bash
PYTHONPATH=backend DATABASE_URL=sqlite:////tmp/asha-demo.db python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

In `frontend`, run `npm ci` and `npm run dev`. Use the documented browser check only with disposable fictional data. Fresh databases seed automatically; existing ones are preserved on startup.

## Deployment recommendation

Use an access-restricted HTTPS staging deployment from this branch after reviewing it. Deploy both the frontend and FastAPI backend, route `/api` correctly, and retain SQLite on persistent storage. Run one backend worker for the current single-user demo. A static frontend deployment alone does not run FastAPI or persist the database.

Keep fictional data and platform-level access protection: the prototype has no login and exposes reset/clear controls. HTTPS is necessary for microphone testing outside localhost, but a deployed site does not prove voice compatibility. Validate on the actual phones and browsers used for the demo. No deployment was performed by this review.
