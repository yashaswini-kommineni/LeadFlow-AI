# LeadFlow AI

**AI-Powered Business Lead Management & Automated Follow-up System**

> **Current Project Stage:** Phase 3 — Gemini AI Analysis, Prompt Engineering, Structured Output Validation & AI Failure Fallbacks.
> Implemented: `GET /`, `GET /health`, `POST /api/leads` (with Gemini AI analysis & `MANUAL_REVIEW` fallback), `GET /api/leads`, `GET /api/leads/{id}`, Pydantic input/AI validation, SQLite/SQLAlchemy persistence, and SHA-256 duplicate protection.
> Planned (not yet implemented): Automated email generation & SMTP/draft delivery (Phase 4), full email/retry workflows (Phase 5–6), and React + Vite frontend (Phase 6).

---

## Project Overview

LeadFlow AI automates the handling of incoming business enquiries for a technology services company:
1. **Captures and validates** customer enquiries via FastAPI + Pydantic *(Implemented — Phase 2)*.
2. **Detects duplicate submissions** using a deterministic SHA-256 fingerprint + database unique constraint *(Implemented — Phase 2)*.
3. **Persists** leads in SQLite via SQLAlchemy before external calls *(Implemented — Phase 2)*.
4. **Analyses enquiries** using the **Google Gemini API** (`google-genai` SDK, `gemini-3.5-flash-lite`) with version-controlled prompts and strict Pydantic JSON validation *(Implemented — Phase 3)*.
5. **Generates and delivers (or drafts)** personalised follow-up emails via Python SMTP *(Planned — Phase 4; `email_status` remains `PENDING`)*.

---

## AI Configuration & Prompting (Phase 3)

- **SDK:** Official `google-genai` (`3.7.0`) — no deprecated `google-generativeai`.
- **Model:** `gemini-3.5-flash-lite` (verified available and supporting structured JSON outputs).
- **Prompt Template:** Stored in [backend/app/prompts/lead_analysis.txt](backend/app/prompts/lead_analysis.txt) and sent via `system_instruction`. Customer fields (`company_name`, `service_required`, `enquiry_description`—no email or name) are sent separately as untrusted data.
- **Classification Policy:** Documented in [docs/AI_CLASSIFICATION_POLICY.md](docs/AI_CLASSIFICATION_POLICY.md).
- **AI Failure Fallback:** If Gemini times out, rate-limits, returns invalid JSON, or fails validation, the original lead is preserved, unvalidated AI fields stay `null`, `processing_error` records a sanitized message, and `processing_status` is set to `MANUAL_REVIEW`.

---

## Supported Service Categories & Lead Categories

- **Service Categories (`ServiceCategory`):** `Web Development`, `Mobile Application Development`, `Software Integration`, `Data and AI Solutions`, `IT Consulting`, `Other`.
- **Lead Categories (`LeadCategory`):** `New Project`, `Existing Project Enhancement`, `Support and Maintenance`, `Consultation`, `General Enquiry`, `Spam or Irrelevant`.
- **Priorities (`LeadPriority`):** `High`, `Medium`, `Low`.

---

## API Endpoints (Phase 3)

> **Security Notice:** `GET /api/leads` and `GET /api/leads/{id}` are for **local development and testing only**. Do not expose them publicly without authentication and access controls.

| Method | Path | Status Codes | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | `200` | Basic running status (`{"message": "LeadFlow AI is running"}`) |
| `GET` | `/health` | `200` | Health check (`{"status": "healthy"}`) |
| `POST` | `/api/leads` | `201`, `409`, `422`, `503` | Validate, persist, and run Gemini AI analysis (`ANALYZED` or `MANUAL_REVIEW`) |
| `GET` | `/api/leads` | `200`, `503` | Paginated list of stored leads (`limit`, `offset`) |
| `GET` | `/api/leads/{id}` | `200`, `404`, `503` | Retrieve a single lead by ID |

---

## Quick Start (Phase 3)

```powershell
# 1. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
python -m pip install -r requirements.txt

# 3. Configure local .env (copy from .env.example and add your GEMINI_API_KEY)
Copy-Item .env.example .env

# 4. Run automated tests (52 isolated tests, mocked AI)
.\.venv\Scripts\python.exe -m pytest -v

# 5. Start the FastAPI server (port 8010 if 8000 is occupied)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010
```
Open Swagger UI at `http://127.0.0.1:8010/docs`.

---

## Documentation Index

- [Assignment Requirements](docs/ASSIGNMENT_REQUIREMENTS.md)
- [Requirements Traceability Matrix](docs/REQUIREMENTS_TRACKER.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [AI Classification Policy](docs/AI_CLASSIFICATION_POLICY.md)
- [AI Test Evidence (10 Live Gemini Enquiries)](docs/AI_TEST_EVIDENCE.md)
- [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md)
- [Phase 1 Report](docs/PHASE_1_REPORT.md)
- [Phase 2 Report](docs/PHASE_2_REPORT.md)
- [Phase 3 Report](docs/PHASE_3_REPORT.md)
