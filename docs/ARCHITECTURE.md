# System Architecture — LeadFlow AI

> **Implementation Status (Phase 8 — Final):**
> All 6 mandatory modules and 5 targeted optional features are implemented and verified (`94` passing Pytest tests, clean React + Vite production build, `0` secret patterns found). Live SMTP delivery remains mock-verified only because no real SMTP credentials are configured in the workspace.

---

## 1. System Architecture

LeadFlow AI uses a modular **client–server monolith** with strict separation between the public customer website and the protected employee workspace:

- **Frontend (`frontend/`):** React 19 + Vite + React Router SPA with two distinct layouts:
  - `PublicLayout` (`/`, `/services`, `/contact`) — NovaTech Services public website and enquiry form.
  - `AdminLayout` (`/admin/login`, `/admin`, `/admin/leads`, `/admin/emails`, `/admin/follow-ups`, `/admin/system`) — Protected LeadFlow AI operator dashboard.
- **Backend API (`backend/app/api/`):** FastAPI REST API split into public lead intake (`leads.py`: `POST /api/leads`) and token-protected admin endpoints (`admin.py`: `/api/admin/*`), plus `GET /` and `GET /health` in `main.py`.
- **Workflow Orchestrator (`backend/app/services/workflow_service.py`):** Coordinates the 8-stage pipeline sequentially using short SQLite transactions so lead data is never silently lost.
- **AI Analysis & Email Generation (`backend/app/services/ai_service.py`, `backend/app/prompts/`):** Integrates with Google Gemini (`gemini-3.5-flash-lite` via `google-genai`), enforces strict Pydantic JSON validation (`AIAnalysis`, `GeneratedEmail`), and applies bounded exponential-backoff retries.
- **Email Service (`backend/app/services/email_service.py`):** Supports `draft` mode (safe default) and `smtp` mode (`smtplib.SMTP` + `STARTTLS` + `EmailMessage`) with atomic `SENDING` claim locks, safe retries, and `email_attempts` audit logging.
- **Persistence Layer (`backend/app/models/`):** SQLite database (`leadflow.db`) managed via pure-Python SQLAlchemy `2.0.44` (`leads` and `email_attempts` tables).

### Architecture Diagram

```mermaid
flowchart LR
    Customer["Prospective Customer"] -->|"Public UI (/contact)"| PUB["PublicLayout (React)"]
    Operator["Sales / Operations Staff"] -->|"Admin UI (/admin)"| ADM["AdminLayout (React)"]
    PUB -->|"POST /api/leads"| API["FastAPI Backend"]
    ADM -->|"GET/POST/PATCH /api/admin/* + X-Admin-Token"| API
    API -->|"Pydantic Validation"| VAL["Input Validator (LeadCreate)"]
    VAL -->|"Valid Lead"| ORCH["Workflow Orchestrator"]
    ORCH -->|"Duplicate Check & Short TX"| DB[("SQLite + SQLAlchemy")]
    ORCH -->|"Analyse + Bounded Retry"| AI["Gemini Service + Prompts"]
    AI -->|"google-genai SDK"| GEMINI["Google Gemini API"]
    ORCH -->|"Generate & Draft/Send"| EMAIL["Email Service"]
    EMAIL -->|"EMAIL_MODE=smtp"| SMTP["SMTP Server (STARTTLS)"]
```

---

## 2. End-to-End Workflow Diagram

```mermaid
flowchart TD
    S1["1. Customer Submission (POST /api/leads)"] --> S2{"2. Pydantic Validation"}
    S2 -->|"Invalid / Missing Fields"| ERR1["HTTP 422 (No DB, AI, or Email)"]
    S2 -->|"Valid"| DUP{"Duplicate Fingerprint Check (SHA-256)"}
    DUP -->|"Duplicate Found"| ERR2["HTTP 409 Conflict (No Duplicate DB Row or Email)"]
    DUP -->|"Unique"| S5A["Persist Lead (processing_status = PENDING)"]
    S5A -->|"DB Failure"| ERR3["HTTP 503 Service Unavailable"]
    S5A --> S3["3. Gemini AI Analysis (Structured JSON + Bounded Retry)"]
    S3 -->|"API Error / Timeout"| FB1["Fallback: processing_status = MANUAL_REVIEW"]
    S3 --> S4{"4. Validate AI JSON (Pydantic extra='forbid')"}
    S4 -->|"Malformed JSON"| FB1
    S4 -->|"Valid JSON"| S5B["5. Update Lead (ANALYSED) + Follow-up Due Timestamp"]
    S5B --> S6["6. Generate Personalised Plain-Text Email"]
    S6 --> S7{"7. Email Delivery (EMAIL_MODE)"}
    S7 -->|"draft"| S8D["8. Save Draft (email_status = DRAFT) + Minimal Public Ack"]
    S7 -->|"smtp success"| S8S["8. Atomic SENDING -> SENT + EmailAttempt"]
    S7 -->|"smtp failure"| S8F["8. email_status = FAILED + EmailAttempt (Lead & AI Preserved)"]
```

---

## 3. Component Summary

| Component | Responsibility |
| :--- | :--- |
| `backend/app/main.py` | Creates FastAPI app, initializes DB via lifespan, configures CORS and validation logging, exposes `GET /`, `GET /health`, and mounts `leads_router` + `admin_router`. |
| `backend/app/core/` | `config.py` (`.env` settings), `constants.py` (status/category/priority enums), `database.py` (SQLAlchemy engine, `SessionLocal`, `Base`, `init_db`, `get_db`), `logging_config.py` (structured key-value logging), `security.py` (`X-Admin-Token` verification via `hmac.compare_digest`). |
| `backend/app/schemas/` | `lead.py` (`LeadCreate`, `PublicLeadAckResponse`, `LeadResponse`, `LeadListResponse`, `EmailAttemptResponse`, `EmailApprovalRequest`, `FollowUpUpdateRequest`, `AdminStatsResponse`) and `ai.py` (`AIAnalysis`, `GeneratedEmail` with `extra="forbid"`). |
| `backend/app/models/` | `lead.py` (`Lead` ORM model) and `email_attempt.py` (`EmailAttempt` audit history model). |
| `backend/app/prompts/` | `lead_analysis.txt` and `email_generation.txt`: Version-controlled prompts with strict JSON schemas, priority rules, and prompt-injection/pricing guardrails. |
| `backend/app/services/` | `lead_service.py`, `ai_service.py`, `email_service.py`, `workflow_service.py`. |
| `backend/app/api/` | `leads.py` (`POST /api/leads`) and `admin.py` (`/api/admin/*`). |
| `frontend/src/` | `layouts/PublicLayout.jsx`, `layouts/AdminLayout.jsx`, `pages/public/*`, `pages/admin/*`, `api/client.js`, `components/`. |

---

## 4. Frontend–Backend Communication

- The React + Vite frontend (`http://localhost:5173` by default, or `5174` if `5173` is occupied) communicates with FastAPI (`http://localhost:8010` or `8011`) via `fetch` in `frontend/src/api/client.js` using `VITE_API_BASE_URL`.
- FastAPI `CORSMiddleware` allows origins configured in `CORS_ORIGINS`.
- Public submissions call `POST /api/leads` and receive only `PublicLeadAckResponse` (`id`, `status: "received"`, `message`, `created_at`).
- Admin routes attach the `X-Admin-Token` header stored in browser `sessionStorage`.

---

## 5. Database Schema

Database: **SQLite** (`leadflow.db`) via **SQLAlchemy 2.0.44**.

### Table: `leads`
| Column | SQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY, AUTOINCREMENT` | Unique Lead ID. |
| `customer_name` | `VARCHAR(120)` | `NOT NULL` | Customer's full name. |
| `email` | `VARCHAR(255)` | `NOT NULL, INDEX` | Normalized lowercase customer email. |
| `company_name` | `VARCHAR(150)` | `NOT NULL` | Customer's organisation name. |
| `service_required` | `VARCHAR(100)` | `NOT NULL` | Service selected on the enquiry form. |
| `enquiry_description` | `TEXT` | `NOT NULL` | Exact original enquiry text submitted by the customer. |
| `requested_service` | `VARCHAR(100)` | `NULLABLE` | AI-classified service category. |
| `lead_category` | `VARCHAR(100)` | `NULLABLE` | AI lead classification (`New Project`, `Consultation`, `Support`, `General Inquiry`, `Spam/Off-topic`). |
| `priority` | `VARCHAR(20)` | `NULLABLE` | `High`, `Medium`, or `Low`. |
| `priority_reason` | `TEXT` | `NULLABLE` | Explanation for assigned priority. |
| `primary_requirements` | `TEXT` | `NULLABLE` | JSON-serialized list of extracted key requirements. |
| `summary` | `TEXT` | `NULLABLE` | Short AI-generated summary. |
| `processing_status` | `VARCHAR(40)` | `NOT NULL, DEFAULT 'PENDING'` | `PENDING`, `ANALYZING`, `ANALYSED`, `MANUAL_REVIEW`. |
| `email_status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'NOT_SENT'` | `NOT_SENT`, `DRAFT`, `SENDING`, `SENT`, `FAILED`. |
| `email_subject` | `VARCHAR(255)` | `NULLABLE` | Generated email subject line. |
| `email_body` | `TEXT` | `NULLABLE` | Generated plain-text email body / draft. |
| `email_approved` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Whether a draft was approved by an operator. |
| `email_approved_at` | `DATETIME` | `NULLABLE` | Timestamp of human email approval. |
| `follow_up_needed` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Flag for follow-up queue. |
| `follow_up_due_at` | `DATETIME` | `NULLABLE` | Calculated due timestamp (`FOLLOW_UP_AFTER_HOURS`). |
| `follow_up_resolved_at` | `DATETIME` | `NULLABLE` | Timestamp when follow-up was resolved. |
| `duplicate_fingerprint` | `VARCHAR(64)` | `NOT NULL, UNIQUE, INDEX` | SHA-256 hash of normalized `email\|service_required\|enquiry_description`. |
| `processing_error` | `TEXT` | `NULLABLE` | Sanitized error details if AI analysis failed. |
| `email_error` | `TEXT` | `NULLABLE` | Sanitized error details if email delivery failed. |
| `retry_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | Number of workflow/AI retry attempts recorded. |
| `created_at` | `DATETIME` | `NOT NULL` | UTC creation timestamp. |
| `updated_at` | `DATETIME` | `NOT NULL` | UTC last-update timestamp. |

### Table: `email_attempts`
| Column | SQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY, AUTOINCREMENT` | Attempt ID. |
| `lead_id` | `INTEGER` | `FOREIGN KEY (leads.id), NOT NULL, INDEX` | Associated lead ID. |
| `mode` | `VARCHAR(20)` | `NOT NULL` | `draft` or `smtp`. |
| `status` | `VARCHAR(20)` | `NOT NULL` | `DRAFT`, `SENT`, or `FAILED`. |
| `recipient_email` | `VARCHAR(255)` | `NOT NULL` | Target recipient address. |
| `subject` | `VARCHAR(255)` | `NOT NULL` | Subject line used for this attempt. |
| `error_message` | `TEXT` | `NULLABLE` | Sanitized SMTP error if failed. |
| `attempted_at` | `DATETIME` | `NOT NULL` | UTC attempt timestamp. |

---

## 6. API Endpoints

| Method | Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Public | Service status JSON (`200`). |
| `GET` | `/health` | Public | Health check (`{"status": "healthy"}`, `200`). |
| `GET` | `/docs` | Public | Interactive Swagger UI documentation. |
| `POST` | `/api/leads` | Public | Validate, deduplicate, persist, and run AI + email workflow (`201`, `409`, `422`, `503`). Returns minimal `PublicLeadAckResponse`. |
| `GET` | `/api/admin/leads` | `X-Admin-Token` | Paginated leads with optional `priority`, `processing_status`, `email_status` filters. |
| `GET` | `/api/admin/leads/interrupted` | `X-Admin-Token` | Inspect interrupted leads stuck in `PENDING`, `ANALYZING`, or `SENDING`. |
| `GET` | `/api/admin/leads/follow-ups` | `X-Admin-Token` | List leads requiring or overdue for follow-up. |
| `GET` | `/api/admin/stats` | `X-Admin-Token` | Operational KPIs (counts by status/priority, drafts awaiting approval, follow-ups due). |
| `GET` | `/api/admin/leads/{lead_id}` | `X-Admin-Token` | Retrieve full lead record including AI output and email draft. |
| `GET` | `/api/admin/leads/{lead_id}/email-attempts` | `X-Admin-Token` | Retrieve chronological email delivery attempt history. |
| `POST` | `/api/admin/leads/{lead_id}/retry-ai` | `X-Admin-Token` | Retry AI analysis and email generation for a lead in `MANUAL_REVIEW`. |
| `POST` | `/api/admin/leads/{lead_id}/retry-email` | `X-Admin-Token` | Retry email delivery for a lead whose email is `FAILED` or `NOT_SENT`. |
| `POST` | `/api/admin/leads/{lead_id}/approve-email` | `X-Admin-Token` | Approve (and optionally edit) a draft email and trigger `EMAIL_MODE` delivery. |
| `PATCH` | `/api/admin/leads/{lead_id}/follow-up` | `X-Admin-Token` | Flag or resolve follow-up status on a lead. |

---

## 7. Security & Reliability Summary

- **Public/Admin Separation:** Public `POST /api/leads` never returns internal AI scores, priority reasons, or email drafts; all operational data requires `X-Admin-Token` verified with `hmac.compare_digest`.
- **Atomic Email Claiming:** `mark_email_sending()` performs a conditional SQL `UPDATE ... WHERE email_status IN (...)` before opening an SMTP connection, preventing duplicate sends under concurrent clicks or retries.
- **No Silent Data Loss:** Short DB commits before external Gemini/SMTP calls guarantee the customer enquiry is preserved even if external APIs fail.
- **Zero Secrets in Repo:** Verified via `scripts/check_secrets.py` and `.gitignore` exclusions (`.env`, `*.db`, `logs/`, `Junior_AI_Automation_Assignment.pdf`).
