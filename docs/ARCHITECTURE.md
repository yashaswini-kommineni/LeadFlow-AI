# System Architecture — LeadFlow AI

> **Implementation Status Notice (Updated in Phase 5):**
> - **IMPLEMENTED (Phases 1–5):** FastAPI app & lifespan DB/logging init (`main.py`), configuration & enums (`core/config.py`, `core/constants.py`, `core/logging_config.py`), SQLite + SQLAlchemy (`core/database.py`), `Lead` & `EmailAttempt` ORM models (`models/lead.py`, `models/email_attempt.py`), Pydantic schemas (`schemas/lead.py`, `schemas/ai.py`), prompt (`prompts/lead_analysis.txt`), Gemini AI service with bounded retries (`services/ai_service.py`), email generation & safe pre-submit SMTP retry (`services/email_service.py`), workflow orchestrator (`services/workflow_service.py`), lead CRUD & interrupted-lead recovery (`services/lead_service.py`), secret scanner (`scripts/check_secrets.py`), and `GET /`, `GET /health`, `POST /api/leads`, `GET /api/leads`, `GET /api/leads/interrupted`, `GET /api/leads/{lead_id}`, `GET /api/leads/{lead_id}/email-attempts` (`api/leads.py`).
> - **PROPOSED (Phase 6):** Human approval endpoint, follow-up reminders, manual retry endpoint, and React + Vite frontend.

---

## 1. Proposed System Architecture `[PROPOSED]`

LeadFlow AI uses a clean, modular **client–server monolith** architecture:
- **Frontend (`frontend/`) `[PROPOSED]`:** React + Vite single-page application providing the public customer enquiry form and (in Phase 6) an internal Lead Management Dashboard.
- **Backend API (`backend/app/api/`) `[PROPOSED]`:** FastAPI REST API handling request validation, HTTP responses, and OpenAPI/Swagger documentation.
- **Workflow Orchestrator (`backend/app/services/`) `[PROPOSED]`:** Plain Python service coordinating the 8-stage pipeline sequentially, ensuring traceability and zero silent data loss.
- **AI Analysis Service (`backend/app/services/` + `backend/app/prompts/`) `[PROPOSED]`:** Integrates with the Google Gemini API via the official `google-genai` Python SDK, using version-controlled prompts and strict Pydantic JSON validation.
- **Email Service (`backend/app/services/`) `[PROPOSED]`:** Uses Python's standard `smtplib` and `email.message.EmailMessage` to send personalised follow-ups or store ready-to-review drafts.
- **Persistence Layer (`backend/app/models/`) `[PROPOSED]`:** SQLite database (`leadflow.db`) managed via SQLAlchemy ORM.

### Mermaid Architecture Diagram `[PROPOSED]`

```mermaid
flowchart LR
    User["Prospective Client / Sales Team"] -->|"HTTP / Browser"| FE["React + Vite Frontend (PROPOSED)"]
    FE -->|"REST JSON (CORS)"| API["FastAPI Backend (Phase 1 Health LIVE / Lead APIs PROPOSED)"]
    API -->|"Pydantic Validation"| VAL["Input Validator (PROPOSED)"]
    VAL -->|"Valid Lead"| ORCH["Python Workflow Orchestrator (PROPOSED)"]
    ORCH -->|"Check & Persist Lead"| DB[("SQLite + SQLAlchemy (PROPOSED)")]
    ORCH -->|"Analyse Enquiry"| AI["Gemini Service + Prompts (PROPOSED)"]
    AI -->|"Google Gen AI SDK"| GEMINI["Google Gemini API"]
    ORCH -->|"Generate & Send/Draft"| EMAIL["SMTP / Draft Email Service (PROPOSED)"]
    EMAIL -->|"SMTP TLS"| SMTP["SMTP Server"]
```

---

## 2. End-to-End Workflow Diagram `[PROPOSED]`

```mermaid
flowchart TD
    S1["1. Lead Submission (POST /api/leads)"] --> S2{"2. Data Validation (Pydantic)"}
    S2 -->|"Invalid / Missing Fields"| ERR1["Reject HTTP 422 (No DB, AI, or Email)"]
    S2 -->|"Valid"| DUP{"Duplicate Check (Email + Window/Hash)"}
    DUP -->|"Duplicate Found"| ERR2["Return HTTP 409 Conflict (Avoid Duplicate Record & Email)"]
    DUP -->|"Unique"| S5A["Persist Valid Lead (processing_status = pending)"]
    S5A -->|"DB Failure"| ERR3["Return HTTP 503 (No Crash, No False Success)"]
    S5A --> S3["3. Gemini AI Analysis (Structured JSON)"]
    S3 -->|"API Error / Timeout"| FB1["Fallback: processing_status = needs_manual_review"]
    S3 --> S4{"4. Validate AI JSON (Pydantic)"}
    S4 -->|"Malformed JSON"| FB1
    S4 -->|"Valid JSON"| S5B["5. Update Lead with AI Category, Priority & Summary"]
    S5B --> S6["6. Generate Personalised Email"]
    S6 --> S7{"7. Email Delivery (smtp vs draft mode)"}
    S7 -->|"Draft Mode"| S8D["8. Update email_status = draft"]
    S7 -->|"SMTP Success"| S8S["8. Update email_status = sent"]
    S7 -->|"SMTP Failure"| S8F["8. Update email_status = failed (Lead & AI Preserved)"]
```

---

## 3. Component Explanations

| Component | Status | Responsibility |
| :--- | :--- | :--- |
| `backend/app/main.py` | **IMPLEMENTED (Phase 1–2)** | Creates the FastAPI app, runs `init_db()` via lifespan, registers routers, and exposes `GET /` and `GET /health`. |
| `backend/app/core/` | **IMPLEMENTED (Phase 2)** | `config.py` (`.env` settings), `constants.py` (`ServiceCategory`, `ProcessingStatus`, `EmailStatus`), `database.py` (SQLAlchemy engine, `SessionLocal`, `Base`, `init_db`, `get_db`). |
| `backend/app/schemas/` | **IMPLEMENTED (Phases 2–3)** | `lead.py` (`LeadCreate`, `LeadResponse`, `LeadListResponse`) and `ai.py` (`AIAnalysis` with `extra="forbid"`). |
| `backend/app/models/` | **IMPLEMENTED (Phase 2)** | `lead.py`: SQLAlchemy `Lead` ORM model mapping to the `leads` SQLite table. |
| `backend/app/prompts/` | **IMPLEMENTED (Phase 3)** | `lead_analysis.txt`: Version-controlled system prompt with priority/category rubrics and prompt-injection rules. |
| `backend/app/services/` | **PARTIAL (Phases 2–3)** | `lead_service.py` and `ai_service.py` (**IMPLEMENTED**). `email_service.py` and `workflow_service.py` (**PROPOSED** for Phase 4). |
| `backend/app/api/` | **IMPLEMENTED (Phase 2)** | `leads.py`: `POST /api/leads`, `GET /api/leads`, `GET /api/leads/{lead_id}`. Retry/approval routes are **PROPOSED**. |
| `frontend/` | **PROPOSED (Phase 6)** | React + Vite UI for submitting leads and viewing the Lead Dashboard. |

---

## 4. Frontend–Backend Communication `[PROPOSED]`

- The React + Vite frontend (running on `http://localhost:5173` during development) communicates with the FastAPI backend (`http://localhost:8000`) via standard HTTP `fetch` calls exchanging JSON payloads.
- FastAPI's `CORSMiddleware` will be configured using `CORS_ORIGINS` from `.env` to allow requests from the Vite dev server without hardcoding origins.
- All validation errors (`422`), duplicate conflicts (`409`), and server/database errors (`503`/`500`) return consistent JSON error objects so the UI can display specific, user-friendly feedback.

---

## 5. Planned Database Schema `[PROPOSED]`

Database: **SQLite** (`leadflow.db`) via **SQLAlchemy ORM**.

### Table: `leads`
| Column | SQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY, AUTOINCREMENT` | Unique Lead ID. |
| `customer_name` | `VARCHAR(120)` | `NOT NULL` | Customer's full name. |
| `email` | `VARCHAR(255)` | `NOT NULL, INDEX` | Customer's email address (normalized lowercase). |
| `company_name` | `VARCHAR(150)` | `NOT NULL` | Customer's organisation name. |
| `service_required` | `VARCHAR(100)` | `NOT NULL` | Service selected by the customer in the form. |
| `original_enquiry` | `TEXT` | `NOT NULL` | Exact enquiry text submitted by the customer. |
| `enquiry_hash` | `VARCHAR(64)` | `NOT NULL, INDEX` | SHA-256 hash of normalized `email + original_enquiry` for duplicate detection. |
| `service_category` | `VARCHAR(100)` | `NULLABLE` | Service category determined by Gemini AI. |
| `lead_category` | `VARCHAR(100)` | `NULLABLE` | Lead classification (e.g., `New Project`, `Consultation`, `Support`, `General Inquiry`, `Spam/Off-topic`). |
| `priority` | `VARCHAR(20)` | `NULLABLE` | `High`, `Medium`, or `Low`. |
| `priority_reason` | `TEXT` | `NULLABLE` | Explanation of why the AI assigned this priority. |
| `primary_requirements` | `TEXT` | `NULLABLE` | JSON-serialized list of extracted key requirements. |
| `ai_summary` | `TEXT` | `NULLABLE` | Short summary generated by Gemini AI. |
| `processing_status` | `VARCHAR(40)` | `NOT NULL, DEFAULT 'pending'` | `pending`, `analysed`, `completed`, `needs_manual_review`. |
| `email_status` | `VARCHAR(20)` | `NOT NULL, DEFAULT 'pending'` | `pending`, `draft`, `sent`, `failed`. |
| `email_subject` | `VARCHAR(255)` | `NULLABLE` | Generated email subject line. |
| `email_body` | `TEXT` | `NULLABLE` | Generated personalised email body / draft. |
| `error_message` | `TEXT` | `NULLABLE` | Traceable error details if AI or email fails. |
| `retry_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | Number of retry attempts made. |
| `follow_up_needed` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Flag for follow-up reminders (Optional Feature). |
| `created_at` | `DATETIME` | `NOT NULL, DEFAULT CURRENT_TIMESTAMP` | Timestamp when lead was received (UTC). |
| `updated_at` | `DATETIME` | `NOT NULL, DEFAULT CURRENT_TIMESTAMP` | Timestamp of last update (UTC). |

---

## 6. API Endpoints

| Method | Path | Status | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | **IMPLEMENTED (Phase 1)** | Returns `{"message": "LeadFlow AI is running"}` (`200`). |
| `GET` | `/health` | **IMPLEMENTED (Phase 1)** | Returns `{"status": "healthy"}` (`200`). |
| `GET` | `/docs` | **IMPLEMENTED (Phase 1)** | Interactive Swagger UI documentation. |
| `POST` | `/api/leads` | **IMPLEMENTED (Phase 2)** | Validate, check duplicate fingerprint, and persist lead (`201`, `409`, `422`, `503`). AI/email orchestration is **PROPOSED (Phases 3–4)**. |
| `GET` | `/api/leads` | **IMPLEMENTED (Phase 2)** | Paginated list of stored leads (`limit`, `offset`). Local development only. |
| `GET` | `/api/leads/{lead_id}` | **IMPLEMENTED (Phase 2)** | Retrieve full details for a single lead (`404` if not found). Local development only. |
| `POST` | `/api/leads/{lead_id}/retry` | **PROPOSED (Phase 5/6)** | Controlled retry for failed AI analysis or failed email delivery. |
| `POST` | `/api/leads/{lead_id}/approve-email` | **PROPOSED (Phase 6)** | Human approval action to send a saved email draft. |

---

## 7. AI Integration Design `[PROPOSED]`

- **SDK & Model:** Official `google-genai` Python SDK calling Gemini (configurable via `GEMINI_MODEL`, e.g., `gemini-2.5-flash`).
- **Service Categories (at least 4 distinct + Other):**
  1. `Web Development`
  2. `Mobile Application Development`
  3. `Software Integration`
  4. `Data & AI Solutions`
  5. `IT Consulting`
  6. `Other`
- **Priority Criteria:**
  - **High:** Clear project scope, stated budget or timeline, urgent deadline, or explicit request for a call/proposal.
  - **Medium:** Genuine business need with moderate detail, exploratory timeline, or missing budget/deadline.
  - **Low:** Vague, very short, informational-only, off-topic, or low-intent enquiry.
- **Structured Output & Validation:**
  - Prompt stored in `backend/app/prompts/lead_analysis_prompt.py`.
  - Requests JSON output matching `LeadAnalysisSchema` (`requested_service`, `lead_category`, `priority`, `priority_reason`, `primary_requirements`, `summary`).
  - Parsed with `json.loads()` and validated with Pydantic `LeadAnalysisSchema.model_validate()`. Unvalidated output is never saved.

---

## 8. Email Integration Design `[PROPOSED]`

- **Transport:** Python `smtplib.SMTP` with `STARTTLS` and `email.message.EmailMessage`.
- **Modes (`EMAIL_MODE`):**
  - `draft` (safe default for development/testing): Generates the personalised email subject and body, saves them to the database, and sets `email_status = "draft"`.
  - `smtp`: Sends the email via configured SMTP credentials and sets `email_status = "sent"` (or `"failed"` on `SMTPException`).
- **Content Guardrails:** Templates/prompts explicitly avoid promising exact prices, fixed delivery dates, or binding commitments.

---

## 9. Error-Handling Strategy `[PROPOSED]`

Covers all 7 mandatory Module 6 scenarios:
1. **Invalid Input:** Pydantic rejects at API boundary (`422`). Nothing is written to DB; no AI or email calls are made.
2. **Missing Customer Information:** Pydantic returns field-level error details identifying the exact missing or empty fields.
3. **LLM / API Failure:** Because the valid lead is persisted *before* calling Gemini, timeouts/rate limits/auth errors never lose the lead. The lead is updated to `processing_status = "needs_manual_review"` with `error_message` recorded.
4. **Invalid AI-Generated JSON:** Caught by `json.JSONDecodeError` / Pydantic `ValidationError`. Unvalidated output is discarded; lead is flagged `needs_manual_review`.
5. **Database Connection Failure:** Caught via `SQLAlchemyError`; API returns HTTP `503 Service Unavailable` with a clear message—never crashes or reports false success.
6. **Email Delivery Failure:** Caught via `smtplib.SMTPException` / `OSError`; `email_status` is set to `"failed"`, `error_message` is recorded, and the lead + AI analysis remain intact for retry.
7. **Duplicate Lead Submissions:** Checked before inserting a new record (see Section 10).

---

## 10. Duplicate Detection Strategy `[PROPOSED]`

- **Rule:** Compute a normalized `enquiry_hash` (SHA-256 of `email.strip().lower() + "|" + normalized_enquiry_text`).
- Before inserting a new lead, query the database for an existing record with the same `email` and `enquiry_hash` created within `DUPLICATE_WINDOW_HOURS` (default `24` hours).
- **Action:** Reject the duplicate submission with HTTP `409 Conflict`, referencing the existing `lead_id`, and **do not** create a duplicate DB row or send a duplicate email.

---

## 11. Security Considerations

- **Implemented in Phase 1:**
  - `.gitignore` excludes `.env`, `.venv/`, `*.db`, `node_modules/`, and `Junior_AI_Automation_Assignment.pdf`.
  - `.env.example` provides placeholder keys only—no real credentials exist anywhere in the repo.
- **Proposed for Phases 2–7:**
  - Strict Pydantic input validation and length limits to prevent oversized payloads.
  - Parameterized SQLAlchemy queries to prevent SQL injection.
  - Environment-driven CORS configuration.
  - Sanitized error responses (never leaking API keys or stack traces to callers).

---

## 12. Key Design Decisions and Trade-offs

| Decision | Rationale | Trade-off |
| :--- | :--- | :--- |
| **Persist valid lead before AI call** | Prevents data loss if Gemini times out, rate-limits, or fails. | Requires updating the row in two steps (`pending` -> `analysed`/`needs_manual_review`). |
| **FastAPI + Pydantic** | Automatic request validation, type safety, and built-in Swagger `/docs`. | Slightly steeper learning curve than Flask, but saves significant boilerplate. |
| **SQLite + SQLAlchemy** | Zero-setup local database file; easy to inspect and test. | Single-writer concurrency limit (acceptable for assessment; easy to swap to PostgreSQL via `DATABASE_URL`). |
| **Python orchestration over n8n** | Keeps all logic in one testable, version-controlled codebase with Pytest support. | No visual drag-and-drop canvas, compensated by Mermaid diagrams and dashboard UI. |
| **Configurable `EMAIL_MODE` (`draft` / `smtp`)** | Enables safe local testing without spamming real addresses, while supporting live SMTP. | Requires switching `EMAIL_MODE=smtp` and valid credentials for live delivery. |
