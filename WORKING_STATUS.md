# Asha: current implementation and verification

Branch: `codex/simple-voice-orders`, based on merged `main` commit `262ca4b`.

The home dashboard is redesigned under the updated request: one large circular microphone, a short welcome, two totals and up to three priority jobs. Technical badges and the duplicate header Speak button are removed from Home. Other pages retain their widths and grids; the conversation has simpler guidance and optional controls. No merge into `main` or deployment was performed.

## Verified capabilities

| Area | Evidence |
| --- | --- |
| Backend | 91 passing tests using disposable SQLite databases and no live provider keys |
| Frontend | TypeScript and Vite production build passed; lint exits successfully with warnings |
| Existing Neha journey | Browser verified: ₹850 order, ₹300 advance, corrected ₹200 second payment, ₹350 due, ₹150 materials, 3 hours, ₹700 after materials |
| Recovery | Browser verified: lost confirmation response, reload and retry create one order; draft survives closing and reopening a tab |
| Guided Hindi booking | Browser verified: one question at a time, reload recovery and explicit confirmation |
| Reminder workflow | Browser and API verified: date/time clarification, confirmation, persisted reminder and no automatic customer message |
| Voice controls | Simulated ASR verified: microphone denial sends nothing; default end-of-sentence sending and question/answer re-listening complete an order from one Home tap; optional manual-send mode remains available |
| Audio fallback | Browser verified with mocked cloud failure and synthesis callbacks: browser speech is used after cloud speech fails |
| Accessibility | Browser verified: Hindi help text, dialog focus, Escape dismissal; new-customer measurement fields are blank |
| Languages | API tests cover English, Hindi and Hinglish summaries, changing language during a draft and repeating replies |
| Financial grounding | Tests cover integer paise, invalid amounts, payment retries, price decreases, backend ₹950 pricing and absence of invented order volume |
| Historical memory | Tests cover historical measurements, confirmed design vocabulary, original Hindi descriptions and working-hour preferences |
| Optional AI | Mocked-provider tests cover schema validation, rejecting invented money, unavailable-provider fallback and retaining known fields/design details |

Browser page loads were checked at 390, 768 and 1440 CSS pixels. No uncaught JavaScript errors or horizontal overflow were observed at the tested phone/desktop sizes. The original 768-pixel navigation overflow is retained under the layout constraint.

The microphone and audio assertions use simulated callbacks, not real speech recordings or audible-quality testing. Existing Python deprecation warnings and frontend lint warnings remain.

## What changed

- Spoken addresses, phone numbers and labelled measurements are read back and saved with the customer on confirmed order creation. Existing customer measurements update; historical order snapshots remain unchanged.
- Customer-only creation and measurement/address updates are supported by speech and confirmation, without an order or form.
- A follow-up can fill multiple order fields. A price sentence is no longer accepted as a customer name; unknown names and ambiguous corrections are clarified.
- Measurement/house/phone numbers are excluded from price extraction. An advance alone does not become the total price.
- Confirmed order replies include actual customer and order IDs; tests verify the same records through both Customers and Pending Work APIs and pages.
- GPT receives unfinished-order context on guided follow-ups. Voice options and capabilities expose actual latest connection/failure status; a present key does not claim a working connection.
- Home Speak starts the same conversation for entry and business questions. Finished speech sends automatically; the mic resumes after a question finishes and stops after success, an answer, Pause, navigation or recognition failure. No extra Send/Save taps are required, while confirmation is still spoken.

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
