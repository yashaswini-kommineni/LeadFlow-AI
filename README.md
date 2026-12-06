# LeadFlow AI

**AI-Powered Business Lead Management & Automated Follow-up System**

> **Current Project Stage:** Phase 2 — Lead Capture, Validation, SQLite Database Integration & Duplicate Protection.
> Implemented: `GET /`, `GET /health`, `POST /api/leads`, `GET /api/leads`, `GET /api/leads/{id}`, Pydantic validation, SQLite/SQLAlchemy persistence, and SHA-256 duplicate protection.
> Planned (not yet implemented): Gemini AI analysis (Phase 3), SMTP/draft email delivery (Phase 4), full Module 6 AI/email failure fallbacks (Phase 5), and React + Vite frontend (Phase 6).

---

## Project Overview

LeadFlow AI automates the handling of incoming business enquiries for a technology services company:
1. **Captures and validates** customer enquiries via FastAPI + Pydantic *(Implemented in Phase 2)*.
2. **Detects duplicate submissions** using a deterministic SHA-256 fingerprint + database unique constraint *(Implemented in Phase 2)*.
3. **Persists** leads in SQLite via SQLAlchemy with `PENDING` processing and email statuses *(Implemented in Phase 2)*.
4. **Analyses enquiries** using the Google Gemini API (`google-genai` SDK) to extract structured JSON *(Planned — Phase 3)*.
5. **Generates and delivers (or drafts)** personalised follow-up emails via Python SMTP *(Planned — Phase 4)*.

---

## Supported Service Categories

Centralized in `backend/app/core/constants.py` (`ServiceCategory` enum):
- `Web Development`
- `Mobile Application Development`
- `Software Integration`
- `Data and AI Solutions`
- `IT Consulting`
- `Other`

---

## Input Validation Rules

Enforced by `LeadCreate` (`backend/app/schemas/lead.py`) before any database write:
- `customer_name`: required, non-empty/non-whitespace-only (trimmed), max 100 characters.
- `email`: required, valid email format (`EmailStr` via `email-validator`), max 254 characters.
- `company_name`: required, non-empty/non-whitespace-only (trimmed), max 150 characters.
- `service_required`: required, must match one of the 6 `ServiceCategory` values.
- `enquiry_description`: required, non-empty/non-whitespace-only, max 5000 characters. **Preserved exactly as submitted** in the database.

---

## Duplicate Detection Strategy

- **Rule:** A submission is a duplicate if it has the same normalized `email`, `customer_name`, `company_name`, `service_required`, and `enquiry_description`.
- **Fingerprint:** Whitespace is collapsed and text is lowercased for fingerprint generation only, serialized deterministically as a JSON array, and hashed with **SHA-256** (`duplicate_fingerprint`).
- **Database Enforcement:** `duplicate_fingerprint` has a `UNIQUE` index/constraint in SQLite, preventing duplicates even under concurrent requests.
- **Limitation:** Rewording the enquiry text produces a different fingerprint (intentional, so different enquiries from the same customer are accepted). Semantic/near-duplicate detection is outside Phase 2 scope.

---

## API Endpoints (Phase 2)

> **Security Notice:** `GET /api/leads` and `GET /api/leads/{id}` are for **local development and testing only**. Do not expose them publicly without authentication and access controls.

| Method | Path | Status Codes | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | `200` | Basic running status (`{"message": "LeadFlow AI is running"}`) |
| `GET` | `/health` | `200` | Health check (`{"status": "healthy"}`) |
| `POST` | `/api/leads` | `201`, `409`, `422`, `503` | Validate and store a new lead |
| `GET` | `/api/leads` | `200`, `503` | Paginated list of stored leads (`limit`, `offset`) |
| `GET` | `/api/leads/{id}` | `200`, `404`, `503` | Retrieve a single lead by ID |

### Database Failure Behaviour
If SQLite fails during insertion or query, the transaction is rolled back (`db.rollback()`) and the API returns **HTTP `503 Service Unavailable`** informing the caller that the submission was not saved and can be retried. False success is never reported.

---

## Quick Start (Phase 2)

```powershell
# 1. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
python -m pip install -r requirements.txt

# 3. Run automated tests (uses isolated temporary SQLite DB)
.\.venv\Scripts\python.exe -m pytest -v

# 4. Start the FastAPI server (port 8010 if 8000 is occupied)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010
```
Open Swagger UI at `http://127.0.0.1:8010/docs`.

---

## Documentation Index

- [Assignment Requirements](docs/ASSIGNMENT_REQUIREMENTS.md)
- [Requirements Traceability Matrix](docs/REQUIREMENTS_TRACKER.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md)
- [Phase 1 Report](docs/PHASE_1_REPORT.md)
- [Phase 2 Report](docs/PHASE_2_REPORT.md)
