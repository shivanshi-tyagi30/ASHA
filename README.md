# Asha — Your Business Remembers Everything. You Just Speak.

> **"Their hands run the business. Their voice grows it."**

Asha is a multilingual, voice-first business intelligence and growth platform built for India's home-based entrepreneurs and informal micro-business owners, beginning with home-based tailors.

Asha transforms everyday spoken interactions into structured, persistent business records that continuously generate personalized insights, financial recommendations, reminders, and business growth opportunities.

---

See [VOICE_GUIDE.md](VOICE_GUIDE.md) for the current voice journeys, language support, optional provider setup, and remaining limitations.

## 1. Architecture & Design Contract

The application uses the design palette declared in [theme.md](theme.md). See [WORKING_STATUS.md](WORKING_STATUS.md) for verified behavior and remaining gaps. Existing page dimensions and layout are preserved.
- **Surfaces & Background**: Warm paper background (`#F7F5F0`), surface cards (`#FFFEFA`), muted surfaces (`#EFECE5`).
- **Typography & Dark Contrast**: Text Primary (`#242321`), Text Secondary (`#625E58`), Inter for sans-serif UI and Georgia for editorial welcome hero headings.
- **Accents**: Restrained purple accent (`#6B4EFF`), pressed (`#5439D6`), subtle accent container (`#EEE9FF`).
- **Semantic Feedback**: Success (`#286346` / `#E7F1E9`), Warning (`#805500` / `#FFF1D6`), Error (`#AD3434` / `#FBEAEA`).
- **Touch & Shape**: Radius 14px for inputs/buttons, 20px for cards, 28px for sheets, minimum 52px button and input height.

### Tech Stack
- **Frontend**: React 19 + TypeScript + Vite + Tailwind CSS + Lucide Icons
- **Backend**: FastAPI + Python 3.13 + Pydantic v2 + SQLAlchemy 2.0
- **Database**: SQLite (`backend/asha.db`) with foreign key enforcement and integer paise financial storage
- **Analytics Engine**: Deterministic financial intelligence (earnings per hour, underpricing alerts, capacity planning, ₹950 pricing formula, what-if simulations)
- **Voice Pipeline**: Wispr Flow dictation integration instructions + Web Speech Recognition fallback + Web Speech Synthesis audio playback with separate display and speech text
- **Data Export**: OpenPyXL multi-sheet Excel generator (.xlsx)
- **Testing**: Automated pytest suite (`pytest backend/tests/`) covering 91 regression tests

---

## 2. Repository Structure

```
ASHA/
├── .env.example                     # Environment template
├── .gitignore                       # Git exclusion rules
├── README.md                        # Documentation & setup guide
├── theme.md                         # Authoritative design tokens contract
│
├── backend/                         # FastAPI Python Backend
│   ├── asha.db                      # SQLite database with foreign keys (auto-created)
│   ├── database.py                  # Engine & SessionLocal with PRAGMA foreign_keys=ON
│   ├── models.py                    # SQLAlchemy relational models (integer paise)
│   ├── schemas.py                   # Pydantic v2 validation & response models
│   ├── main.py                      # REST endpoints & CORS configuration
│   ├── analytics_engine.py          # Deterministic financial intelligence & capacity planner
│   ├── conversational_engine.py     # Multi-turn session state, disambiguation, voice workflows
│   ├── seed_data.py                 # 6+ months realistic tailoring dataset generator
│   ├── excel_export.py              # OpenPyXL multi-sheet Excel exporter
│   ├── requirements.txt             # Python dependencies
│   └── tests/
│       └── test_asha_backend.py     # Pytest automated regression tests
│
└── frontend/                        # React + TypeScript + Vite Frontend
    ├── index.html                   # HTML entry point with Inter font
    ├── vite.config.ts               # Vite configuration with backend proxy (/api)
    ├── tailwind.config.js           # Tailwind theme tokens from theme.md
    ├── postcss.config.js            # PostCSS configuration
    ├── package.json                 # Node dependencies
    └── src/
        ├── App.tsx                  # Root navigation & page routing
        ├── main.tsx                 # React entry point
        ├── index.css                # Base Tailwind & animation directives
        ├── types/                   # TypeScript interfaces
        │   └── index.ts
        ├── services/                # API client & speech recognition/synthesis
        │   ├── api.ts
        │   └── speech.ts
        ├── components/              # Reusable UI components
        │   └── Navigation.tsx
        └── pages/                   # All 8 core connected platform pages
            ├── HomePage.tsx         # A. Home Dashboard
            ├── VoiceAssistantPage.tsx # B. Asha Voice Assistant
            ├── OrdersPage.tsx       # C. Orders Lifecycle
            ├── CustomersPage.tsx    # D. Customer Directory & Measurements
            ├── FinancePage.tsx      # E. Financial Overview & Ledger
            ├── AnalyticsPage.tsx    # F. Business Intelligence & Growth
            ├── RemindersPage.tsx    # G. Reminders & Delivery Planning
            └── SettingsPage.tsx     # H. Settings & Data Ownership
```

---

## 3. Quickstart & Installation

For a single-command local setup on Windows, macOS, or Linux, see [LOCAL_DEVELOPMENT.md](LOCAL_DEVELOPMENT.md): `python scripts/dev.py --setup`.


### Prerequisites
- Python 3.10+ (tested with Python 3.13)
- Node.js 20.19+ or 22.12+ and npm (Vite requirement; tested here with Node v24)

### Step 1: Set Up Backend

1. Navigate to the backend directory and install Python dependencies:
   ```bash
   pip install -r backend/requirements.txt
   ```

2. Seed the database with 6 months of realistic tailoring demo data:
   ```bash
   python backend/seed_data.py
   ```

3. Run automated tests to verify database, calculations, and voice workflows:
   ```bash
   python -m pytest backend/tests/ -v -W ignore
   ```

4. Start the FastAPI backend server:
   ```bash
   PYTHONPATH=backend python -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```
   *The backend will be available at: http://127.0.0.1:8000*
   *Interactive API Docs: http://127.0.0.1:8000/docs*

### Step 2: Set Up Frontend

1. In a separate terminal, navigate to the `frontend` directory and install packages:
   ```bash
   cd frontend
   npm ci
   ```

2. Start the Vite development server:
   ```bash
   npm run dev
   ```
   *The application will open at: http://localhost:5173*

---

## 4. Platform Features & Pages

1. **Home Dashboard**:
   - Dynamic greeting (Shubh Prabhat / Namaste / Shubh Sandhya) based on Asia/Kolkata time.
   - Real-time KPIs derived directly from database: Today's deliveries, Active & Overdue orders, Market dues, Monthly cashflow, and Hourly yield.
   - Daily spoken briefing player.
   - Priority task list and actionable growth recommendations.

2. **Asha Voice Assistant**:
   - Primary input: Wispr Flow dictation instructions.
   - Fallback: Large 64-unit microphone button activating browser SpeechRecognition.
   - Audio readout using speech synthesis with phonetic Indian pronunciation.
   - Structured preview cards with editable fields and explicit Confirm / Correct / Cancel controls.

3. **Orders Hub**:
   - Complete order lifecycle: Pending, In Progress, Completed, Delivered, Cancelled.
   - Repeat previous order button (pre-fills measurements and specs from customer's previous order).
   - Historical measurements snapshot preservation (current measurement updates do not alter past orders).
   - Rescheduling and cancellation with refund tracking.

4. **Customer Ledger**:
   - Persistent customer directory with repeat client indicators.
   - Current measurements vs historical order measurements separation.
   - Order history, lifetime spend, and outstanding dues.

5. **Finance & Cashflow**:
   - Strict distinction between agreed booked value, realized cash received, and earnings after recorded costs.
   - Transparent terminology preventing mislabeling of material margins as net profit.
   - Receipt & expense ledger with modal entry for Cash, UPI, and Bank Transfer.

6. **Business Intelligence & Growth Studio**:
   - **Profitability Yield**: Category table ranking by ₹ / working hour.
   - **Underpricing Alerts**: Identifies categories yielding below desired rate (e.g. ₹200/hr) with recommended price hike explanation.
   - **Capacity Simulator**: "Can I take 5 suits by Saturday?" with committed hours, remaining capacity, and overbooking warning.
   - **Intelligent Pricing Calculator**: Demonstrates the formula `₹150 material + (4 hrs × ₹200/hr) = ₹950`.
   - **What-If Simulation**: Interactive slider modeling rate hikes (e.g. ₹500 to ₹600) with volume elasticity estimates.
   - **Customer Retention**: Identifies inactive customers (>45 days) with one-click reconnect WhatsApp link.

7. **Reminders & Planning**:
   - Upcoming and overdue delivery checklists.
   - Customer payment reminders drafted for user approval (strictly never sent automatically).
   - Spoken daily briefing audio player.

8. **Settings & Data Ownership**:
   - Business profile and language settings.
   - Daily availability (hours/day, days/week) and desired hourly earnings.
   - Instant Excel export (.xlsx) generating a comprehensive multi-sheet workbook.
   - Demo data reset and confirmed data erasure.

---

## 5. Mandatory Voice Workflows Guide

| Workflow | Spoken Command | Asha Response & Behavior |
| --- | --- | --- |
| **Workflow 1: Repeat Order** | *"Neha ka Diwali wala suit phir se banana hai, full sleeves, ₹850, Saturday delivery, ₹300 advance mila hai."* | Disambiguates between Neha Sharma and Neha Verma if ambiguous. Reuses past measurements (bust 36", waist 30", etc.), updates sleeves to full sleeves, calculates ₹850 total, ₹300 advance, ₹550 dues, resolves Saturday in Asia/Kolkata, asks for confirmation, and saves atomically with delivery reminder. |
| **Workflow 2: Complete & Cost** | *"Neha ka suit ho gaya, teen ghante lage aur ₹150 material mein kharch hue."* | Retrieves latest active order, updates status to completed, logs 3.0 labour hours, and records ₹150 material expense. |
| **Workflow 3: Payment Record** | *"Neha ne ₹200 aur de diye."* | Retrieves active dues (₹550), records ₹200 payment, calculates new dues (₹350), and asks: *"₹200 aur mile, ab ₹350 baaki rahenge. Save kar doon?"* |
| **Workflow 4: Custom Vocabulary** | *"Neha wala gala rakhna."* | If unknown, asks: *"Kaunsa gala? Kripya description batayein."* After user explains, stores the definition in `personalised_vocabularies` for future reuse. |
| **Workflow 5: Business Queries** | *"Kal kya deliver karna hai?"*<br>*"Mere kitne paise baaki hain?"*<br>*"Sabse zyada fayda kis kaam mein hua?"*<br>*"Kaunse customers kaafi time se nahi aaye?"* | Retrieves live database records and provides spoken audio response and visual cards. |
| **Corrections & Cancellation** | *"Nahi, 850 tha."*<br>*"Mat save karo."* | Corrects the drafted field without restarting, or safely cancels the pending action. |

---

## 6. Validation and current limitations

Run backend tests from the repository root:
```bash
python -m pytest backend/tests/ -q --disable-warnings
```
Tests use an automatically created disposable SQLite database. They do not reset your development database.

The reviewed branch passes **91 backend tests**, the TypeScript/production build, and browser checks of the main Neha workflow. Lint completes with warnings; Python emits deprecation warnings. Guided workflows are deterministic; optional GPT intent extraction is guarded and requires a key. Live provider quality is not covered by the offline test results. See [WORKING_STATUS.md](WORKING_STATUS.md) for the full verification scope and unresolved features.

With the backend and Vite running against a disposable fictional database, run the browser checks:
```bash
python -m pip install playwright
CHROMIUM_PATH=/usr/bin/chromium python scripts/check_browser.py
```
Use `CHROMIUM_PATH` for your installed Chromium executable, or install Playwright Chromium and pass its path. `ASHA_URL` overrides the default local test URL. The browser check creates fictional orders and payments; use a separate test database.

The frontend uses same-origin `/api` requests through Vite's existing development proxy. A separate API origin can be configured at build time using `VITE_API_BASE_URL`. For a deployed frontend, route `/api` to FastAPI or configure that variable appropriately. Inter is bundled locally rather than fetched from Google Fonts.

The backend loads the root `.env` while preserving existing process settings. Optional GPT intent extraction and Google Cloud TTS adapters are implemented; guided local workflows and browser speech remain available without those providers. Live provider validation requires usable credentials. See [VOICE_GUIDE.md](VOICE_GUIDE.md).
