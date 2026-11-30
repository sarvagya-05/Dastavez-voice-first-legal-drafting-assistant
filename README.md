# Dastavez – Voice-First Legal Document Drafting Assistant for Regional Languages

**Dastavez** (*दस्तावेज़*) is a voice-first legal document drafting web application built for India, tailored specifically to **Madhya Pradesh** legal and property workflows. It replaces slow, error-prone keyboard typing with multilingual voice dictation (**English, Hindi, and Marathi**), deterministic entity extraction, strictly validated pre-approved legal templates, and instant print-ready A4 outputs.

---

## Problem Statement & Target Audience

### Who Faces This Problem?
Across district courts, tehsil offices, and sub-registrar complexes in **Madhya Pradesh** (Bhopal, Indore, Jabalpur, Gwalior, Ujjain, and beyond), thousands of **deed writers**, **advocates' clerks (*munshis*)**, and **notary assistants** draft repetitive residential rental agreements and property sale deeds every day.

### Why Voice Solves It
- **Keyboard Friction in Regional Languages:** Typing names, addresses, Khasra numbers, and currency amounts manually—especially across English and Devanagari (Hindi/Marathi) layouts—is slow and error-prone.
- **Voice Is ~4x Faster Than Typing:** Speaking naturally in Hindi, Marathi, or English lets clerks dictate transaction facts directly while conversing with clients, cutting drafting turnaround from tens of minutes to seconds.
- **Zero-Hallucination Safety:** Unlike open-ended chatbots that can invent invalid or risky legal text, Dastavez **never generates unverified legal clauses**. It strictly binds extracted factual variables into pre-approved Madhya Pradesh legal boilerplate templates.

---

## Core Features & Architecture

```text
Browser UI (MediaRecorder / Audio Upload / Sample Dictation)
   │
   ▼  POST /api/transcribe  &  POST /api/correct-voice  (en | hi | mr)
Speech-to-Text Service (faster-whisper local CPU/int8 + optional OpenAI Whisper API)
   │
   ▼  POST /api/extract  &  POST /api/correct
Multilingual Entity Extractor (EN/HI/MR colloquial terms, spoken numbers, Indic dates)
   │
   ▼  validate_template_fields() [Pydantic extra="forbid", anti-clause & markup guard]
Sandboxed Jinja2 Template Engine (POST /api/render)
   │
   ▼  Localized Pre-Approved MP Templates (en | hi | mr)
Print-Ready A4 / MP Registrar Legal Document (window.print / Save as PDF)
```

### Key Capabilities

| Component | Implementation Highlights |
| --- | --- |
| **100% Offline Local STT** | Uses `faster-whisper` (`medium` on `cpu` with `int8` quantization by default) and bundled **PyAV** to decode browser WebM/Opus, OGG, MP4, and WAV audio directly—requiring **zero API keys** and **no separate FFmpeg install**. Passes English, Hindi, and Marathi Madhya Pradesh legal vocabulary `initial_prompt` hints, includes tuned Silero VAD + `vad_filter=False` retry fallback, and optionally supports OpenAI Whisper API (`STT_ENGINE=auto`) if `OPENAI_API_KEY` is configured. |
| **Structured Entity Extraction** | Deterministic multilingual parser (`backend/extractor.py`) maps colloquial terms (*bhaada, kiraya, kirayedar, makan malik, amanat, kreta, vikreta, vikray mulya, khasra, rakba, bayana, chauhaddi*), Indic SOV word order (*"राजेश शर्मा मकान मालिक हैं"*), Hindi/Marathi months, and spoken Indian numbers (*"fifteen thousand"*, *"forty five lakh"*, *"पांच लाख"*) to typed Pydantic fields. |
| **Pre-Approved MP Templates & Strict Binding** | Six pre-stored Jinja2 templates covering **11-Month Residential Rental Agreement** (citing Section 17(1)(d) of the Registration Act, 1908) and **Property Registry Sale Deed / Vikray Patra** (Transfer of Property Act, 1882 & MP Sampada e-Stamp schedule). `SandboxedEnvironment` + `StrictUndefined` + `validate_template_fields()` reject unapproved keys, HTML/Jinja2 syntax, and custom clause smuggling, and verify all template placeholders at startup. |
| **Independent Output Language & Localized UI** | Dictate in one language (e.g., Hindi or Marathi) and independently choose the **Document Output Language** (`English`, `Hindi`, or `Marathi`). The Review & Corrections form labels, placeholders, preset chips, missing-field alerts, and feedback messages dynamically localize to match the selected output language. |
| **Direct Voice Corrections & Print Export** | Click **Voice Correct** to speak a targeted update (sent directly to `POST /api/correct-voice`), use one-click correction chips or inline editing, monitor audio processing with an animated loading spinner, clear sessions with the **Refresh** button, and export via `Print / Save PDF` with A4 legal paper margins and e-Stamp header space. Built-in EN/HI/MR **Sample Dictations** and **Upload Audio** allow instant offline testing without a microphone. |

---

## Project Structure

```text
.
├── backend/
│   ├── __init__.py
│   ├── config.py                              # Environment settings (runs cleanly without .env or API keys)
│   ├── schemas.py                             # Strict Pydantic models (extra="forbid") & API contracts
│   ├── validator.py                           # Variable whitelist, anti-clause/XSS guard, INR formatting & words
│   ├── stt_service.py                         # Local faster-whisper STT + optional OpenAI Whisper fallback
│   ├── extractor.py                           # Multilingual entity extractor, spoken numbers & correction parser
│   ├── template_engine.py                     # Sandboxed Jinja2 engine & startup template integrity check
│   ├── main.py                                # FastAPI application, endpoints & static frontend hosting
│   └── templates/
│       ├── rental_agreement_mp.html.j2        # MP 11-Month Rental Agreement (English)
│       ├── rental_agreement_mp_hi.html.j2     # MP 11-Month Rental Agreement (Hindi)
│       ├── rental_agreement_mp_mr.html.j2     # MP 11-Month Rental Agreement (Marathi)
│       ├── sale_deed_mp.html.j2               # MP Property Registry Sale Deed (English)
│       ├── sale_deed_mp_hi.html.j2            # MP Property Registry Sale Deed (Hindi)
│       └── sale_deed_mp_mr.html.j2            # MP Property Registry Sale Deed (Marathi)
├── frontend/
│   ├── index.html                             # Split-pane voice-first drafting interface
│   ├── styles.css                             # Layout, spinners, badges & @media print A4 legal sheet styles
│   └── app.js                                 # MediaRecorder capture, localized UI, voice corrections & preview
├── tests/
│   ├── __init__.py
│   ├── test_api.py                            # End-to-end FastAPI endpoint, STT fallback & validation tests
│   ├── test_extractor.py                      # EN/HI/MR extraction, SOV order, spoken numbers & correction tests
│   └── test_validator.py                      # Template integrity, anti-clause/injection & INR formatting tests
├── Dockerfile                                 # Container image definition (exposes port 3000)
├── docker-compose.yml                         # One-command container startup on port 3000
├── requirements.txt                           # Python dependencies
├── .env.example                               # Optional environment variable overrides
├── .gitignore
├── solution.md                                # Implemented MVP architecture & scope summary
└── README.md
```

---

## Prerequisites & Setup

### Prerequisites
- **Local Python setup:** Python **3.11+** and `pip`
- **Containerized setup:** Docker & Docker Compose
- **Browser:** Modern browser (Chrome, Edge, Firefox, or Safari) for `MediaRecorder` microphone capture
- **No API keys or system FFmpeg required** for offline local transcription (`faster-whisper` bundles PyAV)

### Step-by-Step Local Setup

1. **Create and activate a virtual environment (`.venv`):**
   ```powershell
   # Windows PowerShell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   ```bash
   # macOS / Linux
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. *(Optional)* **Configure environment overrides:**
   The application starts and works without a `.env` file. To customize the local Whisper model size (`tiny`, `base`, `small`, `medium`) or optionally enable OpenAI Whisper/LLM assistance, copy `.env.example`:
   ```bash
   cp .env.example .env
   ```

---

## Running the Application

### Option 1: Local FastAPI Server

With `.venv` activated (or calling `.venv` directly):

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 3000
```

Then open **http://127.0.0.1:3000** (or **http://localhost:3000**) in your browser.

### Option 2: Docker Compose (One Command)

```bash
docker compose up --build
```

Then open **http://localhost:3000** in your browser.

### Quick Demo Walkthrough

1. Choose **Document Format** (`11-Month Residential Rental Agreement (MP)` or `Property Registry Sale Deed (MP)`), **Voice Input Language**, and **Document Output Language** (`English`, `Hindi`, or `Marathi`).
2. Click **Start Voice Dictation** (or **Upload Audio**, or **Load Sample** for instant offline testing). While transcribing locally, an animated progress spinner appears next to the record button *(the very first local run downloads and caches the `faster-whisper` weights; subsequent runs are cached and offline)*.
3. Review extracted fields in the localized **Review & Corrections** panel. Click **Voice Correct** to speak an update directly, click a quick correction preset chip, or edit any field inline.
4. Click **Print / Save PDF** to export the formatted legal document, or click **Refresh** in the top bar to clear the transcript and fields for a fresh session.

### API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service status, active STT provider/model config, languages, and schemas |
| `GET` | `/api/samples` | Built-in English, Hindi, and Marathi sample dictations |
| `POST` | `/api/transcribe` | Transcribe uploaded audio (`en`, `hi`, `mr`) via `faster-whisper` / Whisper |
| `POST` | `/api/extract` | Extract strictly validated template variables from transcript text |
| `POST` | `/api/correct` | Apply targeted text correction to existing fields |
| `POST` | `/api/correct-voice` | Transcribe voice correction clip and update targeted fields in one request |
| `POST` | `/api/render` | Validate fields against schema whitelist and render localized MP legal HTML |

---

## Testing

Run the full automated test suite with `pytest`:

```bash
python -m pytest -v
```

The test suite (**25 tests**) covers:
- **Template Integrity & Security (`tests/test_validator.py`):** Verifies all 6 localized Jinja2 templates reference only whitelisted schema variables, rejects unapproved keys/HTML/Jinja2 syntax/custom legal clause injection, and checks Indian Lakh/Crore formatting.
- **Multilingual Extraction (`tests/test_extractor.py`):** Verifies English, Hindi, and Marathi colloquial extraction, Indic SOV sentence ordering, spoken number words, Slash Khasra parsing, Indic month dates, and targeted field corrections.
- **FastAPI Endpoints (`tests/test_api.py`):** Verifies `/api/health`, `/api/transcribe` (local Whisper, VAD retry fallback, hybrid OpenAI fallback, empty audio), `/api/extract`, `/api/correct-voice`, `/api/render` (EN/HI/MR output + strict required validation), and `/` UI serving.
