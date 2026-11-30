# Asha: voice-first tailoring demo

Asha helps a home-based tailor remember work and money and decide what to do next. The existing page layout, sizing, spacing and theme are retained. Labels and prompts are simpler, and Hindi, English and Hinglish are available.

## Using Asha

1. Open the voice page using **Boliye / बोलिए / Speak**.
2. Choose your language. Tap **Suniye / सुनिए / Help** to hear instructions.
3. Press the purple mic. Tell Asha what you need, then press **Bhejiye / भेजिए / Send**.
4. Listen to the read-back. Say or press **Haan / हाँ / Yes** only when it is correct. Say **Mat save karo / मत सेव करो / Don’t save** to discard it.

The optional checkbox sends a finished sentence automatically. It is off initially. It does not keep the microphone listening continuously and it does not skip confirmation before a business record is changed.

If a browser cannot listen, you can type or dictate through Wispr Flow or a phone keyboard. Wispr Flow is external dictation into the text box, not an embedded Wispr API. Browser speech recognition can require Internet access and varies by browser/device.

## Useful things to say

| Need | Example | Behavior |
| --- | --- | --- |
| Guided new order | “Naya order” / “नया काम” | Asks for the customer, garment, agreed price and delivery day, one question at a time. |
| Repeat an order | “Neha ka Diwali wala suit phir se banana hai, full sleeves, 850, Saturday delivery, 300 advance.” | Clarifies the customer, reuses historical measurements and asks before saving. |
| Choose from a list | “Pehla” / “dusra” / “one” / “two” | Selects the same option shown on screen. |
| Record money | “Neha ne 200 aur de diye.” | Uses the confirmed order context or asks which order; reads the remaining dues before saving. |
| Correct money | “Nahi, 250 tha.” | Updates the pending payment/price and asks again. |
| Finish work | “Neha ka suit ho gaya, teen ghante lage, 150 material mein kharch hue.” | Asks for missing hours/costs instead of inventing them; confirms before writing. |
| Set a reminder | “Neha ke paise kal yaad dila dena.” | Asks morning/evening and time, then confirms an in-app reminder. |
| See reminders | “Show reminders” | Reads pending reminders. |
| Change delivery | “Neha Sharma ki delivery reschedule karo.” | Selects an order, asks for a day if needed, then confirms. |
| Cancel an order | “Neha Sharma ka order cancel karo.” | Asks how much money was actually returned when relevant, then confirms. Never sends money. |
| Learn a design | “Neha wala gala rakhna.” | Asks for a description, confirms, remembers it, and reuses it on later orders. |
| Choose a price | “Is design ka kitna loon?” | Asks for missing material cost and hours; reuses the owner's known hourly target. All calculations are backend functions. |
| Change working hours | “Main roz chaar ghante kaam karti hoon.” | Confirms the change before remembering it. |
| Change earning target | “Har ghante 250 rupaye kamana hai.” | Confirms the new hourly target. |
| Compare prices | “Suit ka rate 500 se 600 kar doon?” | Clarifies missing prices/category; compares sales at the same order volume and warns that demand can change. It does not call this profit. |
| Check capacity | “Can I finish five suits by Saturday?” | Uses recorded hours and availability. Asks missing details; withholds estimates when data is insufficient. |
| Hear today’s work | “Aaj kya karna hai?” | Gives a short briefing from the saved records. |
| Repeat a reply | “Dobara bolo” / “Repeat that” | Reads the current question or summary again without repeating the business action. |
| Change reply language | “Hindi mein bolo” / “Speak English” | Changes language while retaining the pending draft. |

Guided booking currently handles one garment record at a time. Bulk capacity can be estimated, but bulk garment booking is not presented as completed functionality.

## Recovery and accessibility

- Unfinished messages, editable drafts and request IDs stay in local browser storage, including when a tab closes. Explicit data reset/clear removes them.
- Server records stay in SQLite. Clearing browser storage does not erase the database.
- Failed requests keep their original retry ID. Do not enter the same payment again; use the retry button.
- Navigation aborts the browser request and audio playback while preserving the pending request for retry. Server request receipts prevent the tested retries from duplicating a confirmed action.
- The existing microphone is brought into view on phone entry without resizing the layout or automatically opening a keyboard/permission prompt.
- Microphone denial, silence and recognition-network failures have simple recovery messages. Typing remains available.
- Dialogs keep keyboard focus inside them, close with Escape and restore focus. Customer selection also works with the keyboard.
- New measurements are blank rather than fictional body sizes. Existing zero/unknown measurements are shown as unknown, not as standard measurements.
- Reduced motion is supported. Spoken feedback does not automatically play on initial page load: use a listening/help button or start a conversation.

## Optional external services

The guided demo does not need keys. To enable optional providers on your laptop:

1. Copy `.env.example` to `.env` in the repository root.
2. Add `OPENAI_API_KEY` for GPT interpretation. `OPENAI_MODEL` defaults to `gpt-4.1-mini`.
3. For Google speech, add `GOOGLE_TTS_API_KEY`, or point `GOOGLE_APPLICATION_CREDENTIALS` at your credential file outside the repository. Enable Cloud Text-to-Speech in that Google project.
4. Restart Asha and refresh the browser. Never paste keys into chat or commit them.

Asha now loads the root `.env` without overriding settings already present in the process. AI extraction is schema-validated, cannot execute database actions and cannot calculate financial results. Missing/refused/invalid AI responses fall back to local handling. Unknown or unsupported requests should be clarified; unrestricted conversational understanding is not guaranteed without a configured provider.

Google speech is requested from the backend, so keys do not go to the browser. Missing/unavailable cloud speech falls back to browser speech. API availability, quotas and charges are controlled by the provider account. No provider charges or deployment are required to use the local guided demo.

## Run and validate

After merging this branch into your checkout:

```sh
git pull --ff-only
python scripts/dev.py --setup
```

Open http://localhost:5173 on that computer. On Windows, `py` can replace `python`. Keep the terminal open. Later launches only need `python scripts/dev.py`.

Backend regression tests:

```sh
# Windows
.venv\Scripts\python.exe -m pytest backend/tests/ -q --disable-warnings
# macOS/Linux
.venv/bin/python -m pytest backend/tests/ -q --disable-warnings
```

Tests use disposable databases and disable real provider credentials. Browser checks require Playwright and Chromium:

```sh
python scripts/check_browser.py
python scripts/check_voice_experience.py
```

Set `CHROMIUM_PATH` to your installed Chromium executable. Set `ASHA_URL` to the actual local website address when using another port. These checks create fictional records: run them only against a disposable demo database. Browser microphone and audio tests use simulated recognizer/synthesis callbacks; they do not prove real recognition accuracy or audible quality.

## Current boundaries

This remains an isolated single-user demo with fictional data, not a multi-user production service. Existing tablet overflow and the five-tab mobile navigation are unchanged by the layout constraint. Some detailed analytics/form copy and customer/garment names remain English; primary navigation, guided prompts and confirmation summaries are localized.

Working-day capacity assumes Monday-first working days and prorates today/deadline days. Holidays and exact shift calendars are not modeled; the assumptions are shown rather than claiming guaranteed delivery. Money after recorded materials is not net profit. Historical previous-month earnings use delivery dates and say so.

Delivery dates are day-based with a default 6 PM time. If no delivery date is given in the shorter legacy order command, the proposed date is explicitly labeled as suggested; the guided “Naya order” flow always asks for a day. Automatic delivery reminders use 9 AM the previous day, or are due immediately if that time has already passed. Custom reminders ask their own time. Reminders are in-app; no background push notification or automatic customer message is sent.

Live GPT understanding and Google audio quality need provider credentials and real-device validation. The Google credentials available during development did not authenticate for speech. No Render deployment or merge into `main` was performed.
