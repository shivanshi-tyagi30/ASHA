# Asha: current implementation and verification

Branch: `codex/voice-first-experience`, based on merged `main` commit `327d842`.

The existing page grids, widths, spacing and breakpoints are retained. Primary labels and instructions are simpler and localized; additional voice functionality uses the existing conversation and confirmation areas. No merge into `main` or deployment was performed.

## Verified capabilities

| Area | Evidence |
| --- | --- |
| Backend | 77 passing tests using disposable SQLite databases and no live provider keys |
| Frontend | TypeScript and Vite production build passed; lint exits successfully with warnings |
| Existing Neha journey | Browser verified: ₹850 order, ₹300 advance, corrected ₹200 second payment, ₹350 due, ₹150 materials, 3 hours, ₹700 after materials |
| Recovery | Browser verified: lost confirmation response, reload and retry create one order; draft survives closing and reopening a tab |
| Guided Hindi booking | Browser verified: one question at a time, reload recovery and explicit confirmation |
| Reminder workflow | Browser and API verified: date/time clarification, confirmation, persisted reminder and no automatic customer message |
| Voice controls | Simulated ASR verified: microphone denial sends nothing; optional end-of-sentence auto-send submits exactly one request |
| Audio fallback | Browser verified with mocked cloud failure and synthesis callbacks: browser speech is used after cloud speech fails |
| Accessibility | Browser verified: Hindi help text, dialog focus, Escape dismissal; new-customer measurement fields are blank |
| Languages | API tests cover English, Hindi and Hinglish summaries, changing language during a draft and repeating replies |
| Financial grounding | Tests cover integer paise, invalid amounts, payment retries, price decreases, backend ₹950 pricing and absence of invented order volume |
| Historical memory | Tests cover historical measurements, confirmed design vocabulary, original Hindi descriptions and working-hour preferences |
| Optional AI | Mocked-provider tests cover schema validation, rejecting invented money, unavailable-provider fallback and retaining known fields/design details |

Browser page loads were checked at 390, 768 and 1440 CSS pixels. No uncaught JavaScript errors or horizontal overflow were observed at the tested phone/desktop sizes. The original 768-pixel navigation overflow is retained under the layout constraint.

The microphone and audio assertions use simulated callbacks, not real speech recordings or audible-quality testing. Existing Python deprecation warnings and frontend lint warnings remain.

## What changed

- Guided order entry, numbered choices, shorter confirmations, repeat/help commands and language switching.
- Hindi/English/Hinglish presentation with Devanagari speech text for Hindi and Hinglish, without requiring AI for the guided flow.
- English/Hinglish and Hindi spoken-number normalization, including common compound Hindi amounts.
- Confirmed in-app reminders, delivery changes and cancellation with actual refund tracking. Cancellation does not send money.
- Voice changes to daily hours, working days and hourly earning targets, confirmed before updating the business profile.
- Guided pricing that asks for missing facts and reuses a known hourly target. No LLM financial calculations.
- Capacity estimates that ask for missing quantity/category/day and withhold invented hours. Working-day and calendar assumptions are disclosed.
- Price-change scenarios that preserve price-cut direction, do not invent a minimum monthly order count and explain revenue versus profit and demand uncertainty.
- Actual requested-day delivery retrieval, previous-month earnings scoped by delivery dates, and customer-dues disambiguation.
- Persistent design vocabulary and preservation of the original Hindi design description.
- Automatic delivery reminders at 9 AM the previous day, or due now if that time has passed. Custom reminders ask their own time.
- Device-local draft/outbox storage, explicit retry IDs, pre-upgrade confirmation-receipt compatibility and request cancellation on navigation.
- Simple microphone recovery messages, optional automatic sending of final transcripts, no submission of uncertain interim recognition, and playback cancellation.
- Optional guarded GPT intent extraction and backend Google Cloud TTS; local workflows and browser speech remain usable when providers are missing or fail.
- `.env` support without overriding injected process configuration. Secrets remain server-side and real keys are not included in the repository.
- Simpler primary page/navigation labels, keyboard dialog behavior and customer selection, and stronger announcement semantics.
- Recorded material costs remain counted after cancellation; returned cash is tracked separately, and manual cancellation cannot return more than received.
- Missing measurements are unknown rather than fictional defaults; legacy zero values remain readable as unknown measurements.
- The dashboard uses the saved business name, and reminder badges count due in-app reminders and refresh periodically.

## External prerequisites and limits

| Area | Remaining limitation |
| --- | --- |
| Live GPT | No OpenAI key was available. The adapter and failure/validation paths are tested with mocks; real model understanding, latency and quota need a configured key. |
| Live Google TTS | The inherited credentials did not authenticate for speech. The HTTPS adapter/locale and browser fallback are tested, but live Google output needs an enabled project and usable credentials. |
| Device speech | Actual Wispr dictation, real browser recognition, accents, workshop noise, speaker quality and mobile autoplay need real-phone validation. |
| Advanced UI copy | Primary navigation, guided prompts and summaries are localized. Some detailed analytics/form copy, proper names and garment terms remain English. |
| Layout | Original tablet overflow and the five-tab mobile navigation remain. Voice journeys can reach supported actions without adding navigation sections. |
| Planning | Monday-first working-day assumptions, prorated partial days and recorded history are used. Exact shift calendars/holidays are not modeled; delivery estimates are not guarantees. |
| Bulk orders | Bulk capacity can be checked; guided booking currently records one garment at a time. |
| Notifications | Reminders are in-app. No OS background push, WhatsApp automation or automatic customer message is sent. |
| Reliability | Isolated single-user, single-process demo. No claim of multi-worker safety or atomic response-receipt recovery across arbitrary hard crashes. |
| Persistence | Browser storage may be cleared/blocked. SQLite must remain on persistent storage for durable hosting; the selected free Render option would be disposable. |
| Production readiness | No login or multi-tenant isolation, formal accessibility certification or target-user usability study. Use fictional data for this demo. |

## Local update

Stop the running launcher with Ctrl+C. After reviewing/merging this branch into your checkout:

```sh
git pull --ff-only
python scripts/dev.py --setup
```

Use `py` on Windows if needed. Open http://localhost:5173 on that computer. Existing `.local/asha.db` records are preserved; new voice memory tables are created automatically. No database reset is required.

See [VOICE_GUIDE.md](VOICE_GUIDE.md) for examples, optional key setup and validation commands. API capabilities report provider configuration, not proof of live provider readiness. Deployment remains paused.
