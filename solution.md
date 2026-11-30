# Dastavez: Voice-First Legal Document Drafting Assistant (MVP)

## Overview
**Dastavez** is a voice-first legal document drafting assistant built for deed writers, advocates' clerks, and notary assistants in India, specifically tailored to **Madhya Pradesh**. It replaces slow manual typing with multilingual voice dictation, deterministic structured entity extraction, strictly validated pre-approved legal templates, and print-ready outputs.

---

## Implemented MVP Scope & Boundaries

### 1. Target Documents (Madhya Pradesh Formats)
- **11-Month Residential Rental Agreement (`rental_agreement_mp`)**
  - Leave & License / Kirayanama format citing Section 17(1)(d) of the Registration Act, 1908 (exempt from compulsory registration for 11-month tenancies) and MP e-Stamp header spacing.
  - Captures Landlord, Tenant, Father/Spouse names, Addresses, ID references, Rented Premises details, Monthly Rent (`kiraya`/`bhaada`), Refundable Security Deposit (`amanat`), Lease Dates (auto-computing the 11-month end date when start date is given), Rent Due Day, Notice Period, and Witnesses.
- **Property Registry / Sale Deed (`sale_deed_mp`)**
  - Vikray Patra format under the Transfer of Property Act, 1882 with MP Sampada e-Stamp & Registration Fee header block, Schedule of Property (*Khasra/Survey/Plot No.*, *Area/Rakba*, *Tehsil & District*), Four Boundaries (*Chauhaddi*), Sale Consideration (*Vikray Mulya*), Earnest Money (*Bayana*), Balance Payment, and Witnesses.

### 2. Supported Languages
- **English (`en`)**
- **Hindi (`hi`)** — Devanagari and transliterated/colloquial legal terms
- **Marathi (`mr`)** — Devanagari and transliterated/colloquial legal terms

### 3. Core Safety Principle: Strict Template Binding
- **Zero Unverified Clause Generation:** Dastavez **never** allows free-form LLM generation of legal clauses.
- Every document schema (`RentalAgreementMPFields`, `SaleDeedMPFields`) uses Pydantic `extra="forbid"`.
- `backend/validator.py` enforces an exact variable whitelist, rejects Jinja2/HTML syntax injection (`{{`, `{%`, `<script>`, HTML tags), and blocks custom legal clause smuggling.
- `backend/template_engine.py` uses Jinja2 `SandboxedEnvironment` with `StrictUndefined` and verifies at startup (`jinja2.meta.find_undeclared_variables`) that every placeholder in the `.j2` templates matches a declared schema variable.

---

## System Architecture

1. **Voice Input & Transcription (`backend/stt_service.py`)**
   - Browser captures microphone audio via `MediaRecorder` (`frontend/app.js`) or accepts local audio file uploads (`POST /api/transcribe`).
   - Local `faster-whisper` (`small` / `cpu` / `int8`, using bundled PyAV without system FFmpeg) transcribes English, Hindi, and Marathi audio using Madhya Pradesh legal domain prompts with zero external API keys required.
2. **Structured Entity Extraction & Corrections (`backend/extractor.py`)**
   - A deterministic multilingual parser maps colloquial terms (*makan malik, kirayedar, bhaada, kiraya, amanat, vikreta, kreta, khasra, rakba, bayana*) and Indian numeric scales (*hazar, lakh, crore*) to typed schema fields.
   - When `OPENAI_API_KEY` is configured, an optional structured JSON pass enhances extraction before merging and passing through `validate_template_fields`.
   - `POST /api/correct` supports targeted voice/text corrections (e.g., *"Change monthly rent to 18000"*) without altering unrelated fields.
3. **Pre-Stored Template Engine (`backend/template_engine.py`, `backend/templates/`)**
   - Injects validated fields into pre-approved HTML/Jinja2 templates with Indian Rupee formatting (`1,50,000`) and Lakh/Crore words (`Rupees Forty Five Lakh Only`).
4. **Minimalist Voice-First Frontend (`frontend/`)**
   - Split-pane web UI with document/language selection, live recording indicator & playback, editable review form with field-update highlights, correction presets, and print-ready A4/legal PDF export (`@media print`).

---

## Tech Stack
- **Backend:** Python 3.11, FastAPI, Pydantic v2, Uvicorn
- **Speech-to-Text:** Local `faster-whisper` (CPU `int8`, PyAV) — 100% offline
- **Template Engine:** Jinja2 (`SandboxedEnvironment`)
- **Frontend:** Vanilla HTML5, CSS3 (`@media print` legal margins), JavaScript (`MediaRecorder` API)
- **Packaging & Tests:** Docker, Docker Compose, Pytest
