# LeadFlow AI

**AI-Powered Business Lead Management & Automated Follow-up System**

> **Current Project Stage:** Phase 5 — Reliability Audit, Bounded Retries, Structured Logging, Interrupted-Lead Inspection & Security Hardening.
> Implemented: End-to-end 8-stage workflow (`POST /api/leads`), bounded exponential-backoff AI retries (`AI_MAX_ATTEMPTS=3`), safe pre-submit SMTP retry, structured sanitized logging (`leadflow.*`), interrupted-lead inspection (`GET /api/leads/interrupted`), local secret scanner (`scripts/check_secrets.py`), and 81 passing automated tests.
> Planned (not yet implemented): React + Vite frontend, Lead Dashboard UI, Human Approval Workflow, and Follow-up Reminders (Phase 6).

---

## Project Overview

1. **Captures and validates** customer enquiries via FastAPI + Pydantic *(Implemented — Phase 2)*.
2. **Detects duplicate submissions** using a deterministic SHA-256 fingerprint + DB unique constraint *(Implemented — Phase 2)*.
3. **Persists** original leads in SQLite before external calls *(Implemented — Phase 2)*.
4. **Analyses enquiries** with **Google Gemini** (`google-genai` SDK, `gemini-3.5-flash-lite`) + strict Pydantic validation and `MANUAL_REVIEW` fallback *(Implemented — Phase 3)*.
5. **Generates and delivers (or drafts)** personalised plain-text acknowledgement emails via Python `smtplib` + `EmailMessage`, recording every attempt in `email_attempts` *(Implemented — Phase 4)*.

---

## Email Modes & Safety Guarantees

- **Approach:** Supports both **draft mode** (`EMAIL_MODE=draft`, default & safe for local testing) and **automatic SMTP delivery** (`EMAIL_MODE=smtp`).
- **Spam Safety:** Enquiries classified as `Spam or Irrelevant` are **always** held as `DRAFT` for manual review, even when `EMAIL_MODE=smtp`.
- **No Unguaranteed Commitments:** Templates never invent prices, discounts, budgets, or delivery dates and never expose internal priority labels (`High`/`Medium`/`Low`).
- **Mocked vs Live Verification:** Draft mode + Gemini AI was live-verified on port `8010`. Live SMTP delivery was not executed because no real SMTP credentials are configured (tested via controlled mocks).

---

## API Endpoints (Phase 4)

> **Security Notice:** `GET /api/leads`, `GET /api/leads/{id}`, and `GET /api/leads/{id}/email-attempts` are for **local development and testing only**. Do not expose publicly without authentication.

| Method | Path | Status Codes | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | `200` | Basic running status |
| `GET` | `/health` | `200` | Health check |
| `POST` | `/api/leads` | `201`, `409`, `422`, `503` | Run complete end-to-end lead capture, AI analysis, and email draft/delivery workflow |
| `GET` | `/api/leads` | `200`, `503` | Paginated list of stored leads |
| `GET` | `/api/leads/interrupted` | `200`, `503` | Identify stale leads in `PENDING`, `ANALYZING`, or `SENDING` for manual reconciliation |
| `GET` | `/api/leads/{id}` | `200`, `404`, `503` | Retrieve a single lead by ID |
| `GET` | `/api/leads/{id}/email-attempts` | `200`, `404`, `503` | Retrieve chronological email attempt history for a lead |

---

## Security & Credential Rules

- **Real credentials belong ONLY in `.env`** (ignored by Git). Never place real API keys or SMTP passwords in `.env.example`, source code, tests, or logs.
- Run the local secret scanner before committing:
  ```powershell
  .\.venv\Scripts\python.exe scripts/check_secrets.py
  ```

---

## Quick Start (Phase 4)

```powershell
# 1. Activate virtual environment & install dependencies
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# 2. Configure local .env (keep EMAIL_MODE=draft for safe testing)
Copy-Item .env.example .env

# 3. Run automated tests (73 isolated tests)
.\.venv\Scripts\python.exe -m pytest -v

# 4. Start the FastAPI server (port 8010 if 8000 is occupied)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010
```

---

## Documentation Index

- [Assignment Requirements](docs/ASSIGNMENT_REQUIREMENTS.md)
- [Requirements Traceability Matrix](docs/REQUIREMENTS_TRACKER.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [AI Classification Policy](docs/AI_CLASSIFICATION_POLICY.md)
- [Email Integration & Workflow](docs/EMAIL_INTEGRATION.md)
- [Phase 3 AI Test Evidence](docs/AI_TEST_EVIDENCE.md)
- [Phase 4 Workflow Test Evidence](docs/WORKFLOW_TEST_EVIDENCE.md)
- [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md)
- [Phase 1–4 Reports](docs/PHASE_4_REPORT.md)
