# LeadFlow AI — AI-Powered Business Lead Management & Automated Follow-up System

**LeadFlow AI** is an end-to-end business lead capture, AI-powered analysis, and automated follow-up system built for **NovaTech Services** (a fictional technology services company). It separates a **public customer website** from a **token-protected employee CRM workspace**.

> **Honest Delivery Disclosure:**
> - **Email Draft Mode (`EMAIL_MODE=draft`):** **Live-verified** end-to-end with real Gemini AI analysis.
> - **Live SMTP Delivery (`EMAIL_MODE=smtp`):** Implemented using Python `smtplib` + `EmailMessage` and **verified via controlled mocks**, but **unverified against a live external SMTP server** because no real SMTP credentials are configured in `.env`. Draft generation does **not** equal actual email delivery.

---

## 1. Business Problem & Objectives

### Business Problem
Technology service companies receive website contact enquiries that are traditionally read, categorised, prioritised, answered, and logged manually by sales teams. This manual process is slow, inconsistent, and allows high-value leads to sit in the same queue as vague or spam enquiries.

### Project Objectives
Automate lead capture, validation, duplicate detection, AI-powered structured analysis, persistence, personalised follow-up email preparation/delivery, and status tracking—while remaining reliable when inputs are poor or external services fail.

---

## 2. Key Features

### Mandatory Modules (Modules 1–6)
1. **Lead Capture & API Integration:** Public NovaTech Services website (`/`, `/services`, `/contact`) + `POST /api/leads` with strict Pydantic validation (`422` on invalid/missing fields) returning only a minimal receipt acknowledgement (`PublicLeadAckResponse`).
2. **AI-Powered Lead Analysis:** Google Gemini (`google-genai` SDK, `gemini-3.5-flash-lite`) with version-controlled prompt ([lead_analysis.txt](backend/app/prompts/lead_analysis.txt)), structured JSON output, independent Pydantic validation (`AIAnalysis`), and prompt-injection safeguards.
3. **Automated Email Integration:** Deterministic plain-text personalised acknowledgement emails (`EmailMessage` + `smtplib`), configurable `draft` (default) and `smtp` modes, header-injection protection, non-committal guardrails, and `email_attempts` history.
4. **Database Integration:** SQLite (`leadflow.db`) via SQLAlchemy 2.0 ORM (`leads` and `email_attempts` tables), non-destructive startup schema compatibility checks, and SHA-256 `duplicate_fingerprint` + `UNIQUE` constraint.
5. **Workflow Automation:** Single `POST /api/leads` submission runs the entire 8-stage pipeline using short database transactions.
6. **Error Handling & Reliability:** Covers all 7 Module 6 scenarios (invalid input, missing info, LLM/API failure, invalid AI JSON, DB failure, email failure, duplicate submissions).

### Targeted Optional Features Implemented
- **Lead Management Dashboard:** Dark-navy/light-content React + Vite CRM (`/admin`, `/admin/leads`) with real DB aggregate KPIs, distribution charts, search, filters, sorting, and pagination.
- **Follow-Up Reminders:** Configurable `FOLLOW_UP_AFTER_HOURS=24`, automatic flagging for non-spam `DRAFT`/`FAILED` leads, and `/admin/follow-ups` resolution (`follow_up_resolved_at`). *(Does not automatically detect external customer email replies.)*
- **Controlled Retry Mechanisms:** Bounded exponential-backoff AI retries (`AI_MAX_ATTEMPTS=3`), safe pre-submit-only SMTP retry, and manual retry endpoint (`POST /api/admin/leads/{id}/retry`) that respects approval and uncertain `SENDING` locks.
- **Human Approval Workflow:** Email Approval Centre (`/admin/emails`) with independent `email_approved` persistence, edit-invalidation, explicit approval before sending, and atomic `SENDING` lock.
- **Logging & Monitoring:** Sanitized `leadflow.*` logging (`LOG_TO_FILE` optional), `GET /api/admin/interrupted`, and `/admin/system`.

---

## 3. Technology Stack

- **Backend:** Python `3.14.5`, FastAPI `0.165.2`, Uvicorn `0.55.0`, Pydantic `2.14.4`, `email-validator` `2.4.0`, `python-dotenv` `1.2.4`
- **Database & ORM:** SQLite + SQLAlchemy `2.0.44` (pure-Python wheel)
- **AI SDK & Model:** Official `google-genai` `3.7.0` (`gemini-3.5-flash-lite`)
- **Email:** Python standard-library `smtplib` + `email.message.EmailMessage`
- **Frontend:** React `19.1.0`, Vite `6.4.6`, React Router `7.6.0`, `lucide-react`, `@rollup/wasm-node`
- **Testing:** Pytest `9.2.0`, HTTPX `0.29.0`

---

## 4. Architecture & End-to-End Workflow

```mermaid
flowchart LR
    Customer["Customer Browser"] -->|"Public: /, /services, /contact"| FE["React + Vite Frontend"]
    Operator["Admin Operator"] -->|"Protected: /admin/*"| FE
    FE -->|"POST /api/leads (Public)"| API["FastAPI Backend"]
    FE -->|"GET/POST /api/admin/* (Bearer Token)"| API
    API --> ORCH["Workflow Orchestrator"]
    ORCH --> DB[("SQLite + SQLAlchemy")]
    ORCH --> AI["Gemini Service (google-genai)"]
    ORCH --> EMAIL["Email / SMTP Service"]
```

**8-Stage Automated Sequence (`POST /api/leads`):**
1. Lead Submission -> 2. Pydantic Input Validation (`422`) -> 3. SHA-256 Duplicate Check (`409`) -> 4. Persist Original Lead (`PENDING`, `PENDING`) -> 5. Gemini AI Analysis with Bounded Retries (`ANALYZING` -> `ANALYZED` or `MANUAL_REVIEW`) -> 6. Deterministic Email Generation -> 7. Save `DRAFT` (or `SENDING` -> `SENT`/`FAILED` in `smtp` mode; spam always held as `DRAFT`) -> 8. Record `EmailAttempt` & return minimal `PublicLeadAckResponse`.

---

## 5. Prerequisites & Installation

- **Python:** 3.12+ (tested on `3.14.5`)
- **Node.js & npm:** Node 20+ (tested on `v24.14.1` / `11.14.0`)

```powershell
# 1. Clone repository and enter directory
cd LeadFlow-AI

# 2. Create and activate Python virtual environment
py -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install pinned Python dependencies (includes pure-Python SQLAlchemy 2.0.44)
python -m pip install -r requirements.txt

# 4. Install frontend dependencies (uses @rollup/wasm-node override in package.json)
cd frontend
npm install
cd ..
```

---

## 6. Environment Configuration

Copy `.env.example` to `.env` and fill in your local values. **Real credentials belong ONLY in `.env`** (never in `.env.example` or source code).

```powershell
Copy-Item .env.example .env
```

Key variables in `.env`:
- `GEMINI_API_KEY`: Your Google Gemini API key
- `GEMINI_MODEL`: `gemini-3.5-flash-lite`
- `ADMIN_TOKEN`: Local operator password/token for `/admin/login` and `/api/admin/*`
- `EMAIL_MODE`: `draft` (safe default) or `smtp`
- `FOLLOW_UP_AFTER_HOURS`: `24`
- `CORS_ORIGINS`: `http://localhost:5173,http://127.0.0.1:5173`

Optional frontend env (`frontend/.env`):
- `VITE_API_BASE_URL=http://127.0.0.1:8010` (defaults to `http://127.0.0.1:8010`).

---

## 7. Running the Application

```powershell
# Terminal 1 — Start FastAPI Backend (use port 8010 or 8011 if 8000 is occupied)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010

# Terminal 2 — Start React + Vite Frontend (default port 5173)
cd frontend
npm run dev
```

- **Customer Website:** `http://localhost:5173/` (`/`, `/services`, `/contact`)
- **Admin Login:** `http://localhost:5173/admin/login` (enter your `ADMIN_TOKEN` from `.env`)
- **Swagger API Docs:** `http://127.0.0.1:8010/docs`

---

## 8. API Endpoints

### Public Endpoints
| Method | Path | Responses | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | `200` | Service running message |
| `GET` | `/health` | `200` | Service health status |
| `POST` | `/api/leads` | `201`, `409`, `422`, `503` | Submit enquiry; returns minimal `PublicLeadAckResponse` only |

### Protected Admin Endpoints (Require `Authorization: Bearer <ADMIN_TOKEN>` or `X-Admin-Token`)
| Method | Path | Description |
| :--- | :--- | :--- |
| `POST` | `/api/admin/auth/verify` | Verify operator token (`200` / `401` / `503`) |
| `GET` | `/api/admin/stats` | Real DB aggregate statistics & recent leads |
| `GET` | `/api/admin/leads` | Search, filter, sort, and paginate leads |
| `GET` | `/api/admin/leads/{id}` | Full lead details + AI analysis + email draft |
| `GET` | `/api/admin/leads/{id}/email-attempts` | Chronological `email_attempts` history |
| `POST` | `/api/admin/leads/{id}/approve-email` | Edit, invalidate/approve, and optionally send via SMTP |
| `GET` | `/api/admin/follow-ups` | Non-spam leads flagged for follow-up |
| `POST` | `/api/admin/leads/{id}/follow-up` | Flag or resolve follow-up reminder |
| `GET` | `/api/admin/interrupted` | Stale leads in `PENDING`, `ANALYZING`, or `SENDING` |
| `POST` | `/api/admin/leads/{id}/retry` | Safe manual retry for `MANUAL_REVIEW` or approved `FAILED` email |

---

## 9. Database Schema

- **`leads`:** `id` (PK), `customer_name`, `email`, `company_name`, `service_required`, `enquiry_description` (exact original text), `requested_service`, `lead_category`, `priority`, `priority_reason`, `primary_requirements` (JSON), `summary`, `processing_status`, `email_status`, `email_subject`, `email_body`, `email_approved`, `email_approved_at`, `follow_up_needed`, `follow_up_due_at`, `follow_up_resolved_at`, `duplicate_fingerprint` (SHA-256, `UNIQUE`), `processing_error`, `email_error`, `retry_count`, `created_at`, `updated_at`.
- **`email_attempts`:** `id` (PK), `lead_id` (`FK -> leads.id` cascade delete), `attempted_at`, `delivery_mode` (`draft`, `smtp`, `human_approval`), `outcome` (`DRAFT`, `EDITED`, `APPROVED`, `SENT`, `FAILED`), `error_message` (sanitized).

---

## 10. AI Classification & Priority Rules

Defined in [docs/AI_CLASSIFICATION_POLICY.md](docs/AI_CLASSIFICATION_POLICY.md):
- **Service Categories:** `Web Development`, `Mobile Application Development`, `Software Integration`, `Data and AI Solutions`, `IT Consulting`, `Other`.
- **Lead Categories:** `New Project`, `Existing Project Enhancement`, `Support and Maintenance`, `Consultation`, `General Enquiry`, `Spam or Irrelevant`.
- **Priorities:** `High` (clear scope + buying signal like budget/deadline/call request), `Medium` (genuine business interest without strong buying signals), `Low` (spam, vague, or minimal commercial intent). Missing budget alone does not make a lead `Low`; urgent spam phrasing does not make spam `High`.

---

## 11. Testing & Build Verification

```powershell
# Run all 101 automated backend tests (isolated temporary SQLite DBs, mocked external calls)
.\.venv\Scripts\python.exe -m pytest -q

# Build React + Vite frontend
cd frontend
npm run build
cd ..

# Run local secret scanner
.\.venv\Scripts\python.exe scripts/check_secrets.py
```

- **Backend Pytest:** `101 passed` (`0` failed, `0` skipped, `0` warnings).
- **Frontend Build:** `vite v6.4.6` built `dist/` (`1655 modules transformed`).
- **Secret Check:** `0 secret patterns found` across `81` scanned files.

---

## 12. Windows Compatibility Solutions

1. **Pure-Python SQLAlchemy (`2.0.44`):** Windows Application Control blocked the compiled `_collections_cy.pyd` extension in `sqlalchemy 2.1.10`. `requirements.txt` pins `sqlalchemy==2.0.44` (`py3-none-any.whl`).
2. **Rollup WASM (`@rollup/wasm-node`):** Windows Application Control blocked `@rollup/rollup-win32-x64-msvc`. `frontend/package.json` uses `"overrides": { "rollup": "npm:@rollup/wasm-node@^4.40.0" }`.
3. **Python Launcher (`py`):** Use `.\.venv\Scripts\python.exe -m pytest` if `python` points to the Windows Store alias.

---

## 13. Security & Known Limitations

- `.gitignore` excludes `.env`, `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `*.db`, `logs/`, and `Junior_AI_Automation_Assignment.pdf`.
- **Known Limitations:** Live SMTP delivery is unverified (draft mode is live-verified); `ADMIN_TOKEN` is a shared local demonstration token without multi-user RBAC or HTTPS; follow-up reminders do not detect external email replies.

---

## 14. Screenshots & Demonstration Video

- **Screenshots:** Capture instructions for `screenshots/01_customer_homepage.png` – `15_automated_test_results.png` are in [docs/SCREENSHOT_CAPTURE_GUIDE.md](docs/SCREENSHOT_CAPTURE_GUIDE.md).
- **Demonstration Video:** *Placeholder — 3–5 minute walkthrough to be recorded by the candidate using [docs/DEMO_VIDEO_SCRIPT.md](docs/DEMO_VIDEO_SCRIPT.md).*
