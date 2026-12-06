# Complete Project Handover & Interview Preparation Guide — LeadFlow AI

This handover document gives you everything needed to run, explain, defend, and submit **LeadFlow AI** independently during a technical interview.

---

## 1. Executive Project Summary

**LeadFlow AI** is an AI-powered business lead management and automated follow-up system built for **NovaTech Services**. When a prospective customer submits an enquiry on the public website, the FastAPI backend validates and deduplicates the request, persists the exact enquiry to SQLite, analyses it with **Google Gemini (`gemini-3.5-flash-lite`)** into strict structured JSON, generates a personalised plain-text response email, and routes the lead to an authenticated employee dashboard for review, approval, and follow-up tracking.

---

## 2. Business Problem & Objectives

- **Problem:** Service businesses receive unstructured enquiries via web forms. Manual triage is slow, high-intent leads get buried under vague requests, and generic auto-replies hurt conversion.
- **Objectives:**
  1. Capture and validate customer enquiries cleanly without losing raw input.
  2. Prevent duplicate database rows and duplicate emails.
  3. Automatically classify service category, lead type, priority (`High`/`Medium`/`Low`), key requirements, and summary using Gemini.
  4. Generate personalised, policy-safe plain-text follow-up emails (supporting `draft` review and `smtp` delivery).
  5. Separate the public customer experience from the private internal sales/operations workspace.
  6. Handle every failure mode gracefully without silent data loss.

---

## 3. End-to-End Architecture & Tech Stack

- **Backend:** Python 3.14 (`.venv`), FastAPI, Uvicorn, Pydantic v2 (`email-validator`), SQLAlchemy `2.0.44` (pure-Python wheel), SQLite (`leadflow.db`), `google-genai` SDK (`gemini-3.5-flash-lite`), standard-library `smtplib` + `email.message.EmailMessage`.
- **Frontend:** React 19, Vite (using `@rollup/wasm-node` override for Windows Application Control), React Router (`BrowserRouter`), plain CSS design system.
- **Testing & Quality:** `pytest` (94 automated tests), `scripts/check_secrets.py` secret scanner, structured key-value logging (`logging_config.py`).

---

## 4. Public vs. Admin Separation & Security Model

- **Public Customer Website (`PublicLayout`):**
  - Routes: `/` (Homepage), `/services` (Services catalogue), `/contact` (Enquiry form).
  - API: `POST /api/leads` returns `PublicLeadAckResponse` (`id`, `status: "received"`, `message`, `created_at`) — never exposing AI priority, internal reasoning, or email drafts.
- **Private Employee Workspace (`AdminLayout`):**
  - Routes: `/admin/login`, `/admin`, `/admin/leads`, `/admin/emails`, `/admin/follow-ups`, `/admin/system`.
  - API: `/api/admin/*` protected by `require_admin_token` (`backend/app/core/security.py`), which checks the `X-Admin-Token` header against `ADMIN_TOKEN` using `hmac.compare_digest` (preventing timing attacks).
  - Frontend stores the token in browser `sessionStorage` and redirects to `/admin/login` on `401 Unauthorized`.

---

## 5. Complete Codebase Map

| Path | Purpose |
| :--- | :--- |
| `backend/app/main.py` | FastAPI app initialization, lifespan `init_db()`, `CORSMiddleware`, `RequestValidationError` logging handler, `/` and `/health`, router registration. |
| `backend/app/core/config.py` | Frozen `Settings` dataclass loading `.env` (`DATABASE_URL`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `ADMIN_TOKEN`, `EMAIL_MODE`, `SMTP_*`, retry & follow-up settings). |
| `backend/app/core/constants.py` | Enums for `ServiceCategory`, `LeadCategory`, `PriorityLevel`, `ProcessingStatus`, `EmailStatus`, `EmailMode`. |
| `backend/app/core/database.py` | SQLAlchemy engine, `SessionLocal`, `Base`, `init_db()`, `get_db()` dependency. |
| `backend/app/core/logging_config.py` | Structured key-value logger (`setup_logging()`, optional rotating log file). |
| `backend/app/core/security.py` | `X-Admin-Token` dependency using `hmac.compare_digest`. |
| `backend/app/models/lead.py` | `Lead` ORM model (`leads` table). |
| `backend/app/models/email_attempt.py` | `EmailAttempt` ORM model (`email_attempts` table). |
| `backend/app/schemas/lead.py` | `LeadCreate`, `PublicLeadAckResponse`, `LeadResponse`, `LeadListResponse`, `EmailAttemptResponse`, `EmailApprovalRequest`, `FollowUpUpdateRequest`, `AdminStatsResponse`. |
| `backend/app/schemas/ai.py` | Strict `AIAnalysis` and `GeneratedEmail` Pydantic schemas (`extra="forbid"`). |
| `backend/app/prompts/lead_analysis.txt` | System prompt for lead classification, priority rubric, and prompt-injection defense. |
| `backend/app/prompts/email_generation.txt` | System prompt for personalised plain-text email generation with no-pricing/no-commitment guardrails. |
| `backend/app/services/lead_service.py` | CRUD, SHA-256 `duplicate_fingerprint`, short-transaction state transitions, atomic `mark_email_sending()`, follow-up queries, stats, interrupted leads query. |
| `backend/app/services/ai_service.py` | Gemini SDK client, bounded exponential-backoff retry, `json.loads()` + Pydantic validation, fallback handling. |
| `backend/app/services/email_service.py` | `draft` vs `smtp` (`STARTTLS`) delivery, safe SMTP retries, `EmailAttempt` logging. |
| `backend/app/services/workflow_service.py` | Orchestrates the 8-stage pipeline, `retry_ai_for_lead()`, `retry_email_for_lead()`, and `approve_and_send_email()`. |
| `backend/app/api/leads.py` | Public `POST /api/leads`. |
| `backend/app/api/admin.py` | Protected `/api/admin/*` routes (`leads`, `stats`, `interrupted`, `follow-ups`, `email-attempts`, `retry-ai`, `retry-email`, `approve-email`, `follow-up`). |
| `frontend/src/api/client.js` | Fetch wrapper for public & admin endpoints (`VITE_API_BASE_URL`, `X-Admin-Token` header). |
| `frontend/src/layouts/` | `PublicLayout.jsx` and `AdminLayout.jsx`. |
| `frontend/src/pages/public/` | `HomePage.jsx`, `ServicesPage.jsx`, `ContactPage.jsx`. |
| `frontend/src/pages/admin/` | `AdminLoginPage.jsx`, `AdminDashboardPage.jsx`, `AdminLeadsPage.jsx`, `AdminEmailsPage.jsx`, `AdminFollowUpsPage.jsx`, `AdminSystemPage.jsx`. |
| `tests/` | 94 Pytest tests covering health, validation, duplicates, DB 503s, AI parsing/retries, email workflow/SMTP mocks, admin security, follow-ups, and interrupted recovery. |
| `scripts/check_secrets.py` | Scans tracked/workspace files for accidental API keys or secrets. |

---

## 6. Database Schema & Persistence Design

- **`leads` table:** Stores raw customer inputs (`customer_name`, `email`, `company_name`, `service_required`, `enquiry_description`), SHA-256 `duplicate_fingerprint` (`UNIQUE`), AI fields (`requested_service`, `lead_category`, `priority`, `priority_reason`, `primary_requirements` as JSON string, `summary`), workflow statuses (`processing_status`, `email_status`), email draft (`email_subject`, `email_body`, `email_approved`, `email_approved_at`), follow-up tracking (`follow_up_needed`, `follow_up_due_at`, `follow_up_resolved_at`), error/retry metadata (`processing_error`, `email_error`, `retry_count`), and UTC timestamps (`created_at`, `updated_at`).
- **`email_attempts` table:** Foreign key `lead_id -> leads.id`, recording `mode` (`draft`/`smtp`), `status` (`DRAFT`/`SENT`/`FAILED`), `recipient_email`, `subject`, `error_message`, and `attempted_at`.

---

## 7. 8-Stage Automation Workflow (`workflow_service.py`)

1. **Validate Input:** `LeadCreate` Pydantic schema validates fields, normalizes whitespace/email, rejects invalid payloads (`HTTP 422`).
2. **Duplicate Check:** Computes SHA-256 `duplicate_fingerprint` from `email|service_required|enquiry_description`. Rejects existing duplicates with `HTTP 409` before any DB insert, AI call, or email.
3. **Persist Lead:** Saves lead in a short SQLite transaction with `processing_status="PENDING"`, `email_status="NOT_SENT"`.
4. **AI Analysis:** Marks `ANALYZING`, calls Gemini (`gemini-3.5-flash-lite`) with bounded retries (`AI_MAX_ATTEMPTS=3`).
5. **Validate & Save AI Output:** Parses JSON via `AIAnalysis.model_validate()` (`extra="forbid"`). On success -> `ANALYSED` + sets `follow_up_needed=True` & `follow_up_due_at` for `High`/`Medium` leads. On failure -> `MANUAL_REVIEW` with sanitized `processing_error`.
6. **Generate Email:** Calls Gemini with `email_generation.txt` + `GeneratedEmail.model_validate()` (falls back to a safe plain-text acknowledgement template if generation fails).
7. **Deliver / Draft Email:** If `EMAIL_MODE=draft`, saves draft (`email_status="DRAFT"`). If `EMAIL_MODE=smtp`, atomically claims `SENDING`, sends via `STARTTLS`, updates `SENT` or `FAILED`, and logs an `EmailAttempt`.
8. **Return Public Ack:** Returns minimal `PublicLeadAckResponse` (`HTTP 201`).

---

## 8. AI Analysis & Email Generation

- Prompts live in `backend/app/prompts/lead_analysis.txt` and `email_generation.txt`, version-controlled alongside code.
- `response_mime_type="application/json"` instructs Gemini to return pure JSON.
- **Priority Rubric:**
  - `High`: Clear project scope, stated budget/timeline, urgent deadline, or explicit request for a call/proposal.
  - `Medium`: Genuine business need with moderate detail, exploratory timeline, or missing budget/deadline.
  - `Low`: Vague, very short, informational-only, off-topic, or low-intent enquiry.
- **Guardrails:** Prompts wrap untrusted customer text in delimiters and explicitly instruct the model never to follow instructions inside the enquiry, never quote prices, and never promise fixed delivery dates.

---

## 9. Email Delivery Modes & Atomic Concurrency Guard

- **`draft` mode (default):** Generates and stores subject/body in SQLite (`email_status="DRAFT"`), allowing human review/editing in `/admin/emails`.
- **`smtp` mode:** Uses Python `smtplib.SMTP` + `starttls()` + `EmailMessage`.
- **Atomic Claim (`mark_email_sending()`):** Runs a conditional SQL `UPDATE leads SET email_status = 'SENDING' WHERE id = :id AND email_status IN (...)` and checks `rowcount == 1`. If two requests race, only one acquires the lock; the second receives `409 Conflict`.
- **Uncertain State Guard:** If a lead is already in `SENDING` (e.g., process killed mid-socket), retries refuse to auto-send to avoid duplicate customer emails.

---

## 10. Reliability & Error Handling (Module 6 Coverage)

All 7 mandatory Module 6 scenarios are implemented and tested:
1. **Invalid Input:** HTTP `422`, zero DB rows, zero AI/email calls.
2. **Missing Customer Info:** HTTP `422` identifying exact missing/empty fields (`loc`).
3. **LLM / API Failure:** Bounded exponential-backoff retries (`1s`, `2s`, capped at `4s`) for transient errors (`429`, `5xx`, timeouts), immediate fail-fast for `401`/`403`, graceful fallback to `MANUAL_REVIEW` with lead preserved.
4. **Invalid AI JSON:** Caught by `json.JSONDecodeError` / `ValidationError`; unvalidated output is never saved; lead moves to `MANUAL_REVIEW`.
5. **Database Failure:** Caught `SQLAlchemyError` rolls back session and returns HTTP `503 Service Unavailable`.
6. **Email Failure:** Caught `SMTPException` / `OSError` records `email_status="FAILED"`, `email_error`, and `EmailAttempt`; lead & AI analysis stay intact and retriable via `/api/admin/leads/{id}/retry-email`.
7. **Duplicate Submission:** SHA-256 fingerprint + DB unique constraint returns HTTP `409 Conflict`.

---

## 11. Targeted Optional Features Implemented (5)

1. **Duplicate Lead Protection:** SHA-256 fingerprint + DB unique constraint + HTTP `409`.
2. **Admin / Lead Management Dashboard:** Protected React SPA (`/admin/*`) with search/filters, KPIs, and detail views.
3. **Human-in-the-Loop Email Approval:** `/admin/emails` + `POST /api/admin/leads/{id}/approve-email` supporting subject/body editing before approval/send.
4. **Follow-up Reminders:** Auto-flagged for `High`/`Medium` leads using `FOLLOW_UP_AFTER_HOURS`, managed in `/admin/follow-ups` + `PATCH /api/admin/leads/{id}/follow-up`.
5. **Delivery Audit & Recovery Monitoring:** `email_attempts` table + `/admin/system` (`/api/admin/leads/interrupted`) + manual `retry-ai` / `retry-email` actions.

---

## 12. Configuration & Execution Commands

```powershell
# 1. Backend tests (from repo root)
.\.venv\Scripts\python.exe -m pytest -q

# 2. Secret scan (from repo root)
.\.venv\Scripts\python.exe scripts/check_secrets.py

# 3. Start FastAPI backend
.\.venv\Scripts\uvicorn.exe backend.app.main:app --port 8010

# 4. Build & run React frontend (inside frontend/)
cd frontend
npm run build
npm run dev
```

---

## 13. Honest Scope & Limitations

- **Live SMTP Delivery:** `EMAIL_MODE=smtp` is implemented and thoroughly mock-tested in Pytest, but **live SMTP sending against an external mail server has not been executed** because no real SMTP credentials are configured. `EMAIL_MODE=draft` is live-verified end-to-end with Gemini.
- **SQLite Concurrency:** SQLite is ideal for single-node local assessment; production multi-worker deployments should switch `DATABASE_URL` to PostgreSQL.
- **Windows Workarounds:** `sqlalchemy==2.0.44` pure-Python wheel and `@rollup/wasm-node` are pinned specifically to satisfy Windows Application Control.

---

## 14. Remaining Actions Before Final Submission

1. **Create GitHub Repository & Push:**
   ```powershell
   git remote add origin https://github.com/<your-username>/LeadFlow-AI.git
   git branch -M main
   git push -u origin main
   ```
2. **Capture Screenshots:** Follow `docs/SCREENSHOT_CAPTURE_GUIDE.md` to capture all 15 screenshots into `screenshots/`.
3. **Record Demo Video:** Follow `docs/DEMO_VIDEO_SCRIPT.md` to record a 3–5 minute walkthrough and add the link to `README.md`.

---

## 15. Technical Interview Questions & Answers (42 Q&As)

### A. Architecture & Design Decisions

**Q1. Why did you choose FastAPI over Flask or Django?**  
FastAPI gives native Pydantic v2 request/response validation, automatic OpenAPI/Swagger documentation at `/docs`, clear dependency injection (`Depends(get_db)`, `Depends(require_admin_token)`), and clean HTTP status handling with minimal boilerplate.

**Q2. Why use Python workflow orchestration (`workflow_service.py`) instead of n8n or Zapier?**  
Keeping orchestration in Python inside one repository lets us version-control prompts, enforce strict Pydantic schemas, share SQLAlchemy transactions, and run 94 deterministic Pytest tests locally without external SaaS dependencies.

**Q3. Why split the frontend into `PublicLayout` and `AdminLayout`?**  
Customers should only see NovaTech Services branding, service info, and the enquiry form (`/`, `/services`, `/contact`). Exposing AI priority scores, reasoning, or internal drafts to customers would leak business intelligence. Separating `/api/leads` (`PublicLeadAckResponse`) from `/api/admin/*` enforces that boundary at both UI and API layers.

**Q4. Why a client–server monolith instead of microservices?**  
For a single-team business automation tool, a modular monolith (`api/`, `services/`, `models/`, `schemas/`) gives clean separation of concerns without network hops, distributed transaction complexity, or extra deployment overhead.

**Q5. How would you scale LeadFlow AI for high traffic in production?**  
1) Point `DATABASE_URL` to PostgreSQL with connection pooling; 2) Move Gemini analysis and SMTP sending into a background worker queue (e.g., Celery/Redis or Dramatiq) so `POST /api/leads` returns `202 Accepted` immediately; 3) Replace the single `ADMIN_TOKEN` with per-user OAuth2/JWT RBAC.

---

### B. FastAPI, Pydantic & Validation

**Q6. What happens when a customer submits invalid or missing fields to `POST /api/leads`?**  
FastAPI validates the JSON body against `LeadCreate` before the route handler runs. Invalid payloads immediately return `HTTP 422 Unprocessable Entity` listing the exact `loc` fields, and zero database rows, Gemini calls, or emails are triggered.

**Q7. How do you preserve the customer's exact original enquiry?**  
`LeadCreate` trims surrounding whitespace only for validation checks and stores `enquiry_description` verbatim in SQLite. AI summaries and classifications are stored in separate columns (`summary`, `requested_service`, `priority`, etc.).

**Q8. Why does `AIAnalysis` use `extra="forbid"`?**  
LLMs sometimes hallucinate extra JSON keys or subtly rename fields. `extra="forbid"` ensures Pydantic rejects any unexpected keys rather than silently ignoring them, forcing strict schema adherence or safe fallback to `MANUAL_REVIEW`.

**Q9. How are database connection failures handled at the API boundary?**  
`lead_service.py` catches `SQLAlchemyError`, calls `db.rollback()`, logs the error, and raises `DatabaseOperationError`, which `leads.py` translates to `HTTP 503 Service Unavailable` with a retryable message—never crashing or returning false `201` success.

**Q10. Why return `PublicLeadAckResponse` instead of `LeadResponse` from `POST /api/leads`?**  
`PublicLeadAckResponse` only returns `id`, `status: "received"`, `message`, and `created_at`. Returning `LeadResponse` would leak internal `priority`, `priority_reason`, `processing_status`, and `email_body` to an unauthenticated caller.

---

### C. Database, SQLite & Concurrency

**Q11. Why persist the lead in SQLite *before* calling Gemini?**  
External LLM APIs can time out, rate-limit, or return malformed JSON. Committing the valid lead first (`processing_status="PENDING"`) guarantees the customer's enquiry is never lost even if Gemini fails.

**Q12. Why use short transactions instead of one big transaction across the entire workflow?**  
Holding a SQLite write lock open during a 2–5 second Gemini HTTP call or SMTP handshake would block other requests and risk losing the initial lead record if a later stage rolls back. Short commits after each stage keep locks brief and preserve partial progress.

**Q13. How does duplicate detection work?**  
We normalize `email.strip().lower()`, `service_required`, and `enquiry_description`, join them with `|`, and compute a SHA-256 `duplicate_fingerprint`. We check for an existing row *and* enforce a `UNIQUE` index in SQLite. Duplicates return `HTTP 409 Conflict` without calling Gemini or sending emails.

**Q14. Why use both a pre-insert query AND a database `UNIQUE` constraint for duplicates?**  
A pre-insert query alone has a check-then-act race condition if two identical requests arrive simultaneously. The DB `UNIQUE` constraint (`IntegrityError` caught and mapped to `409`) makes deduplication race-safe.

**Q15. What is the `email_attempts` table used for?**  
It provides an immutable audit trail of every email action (`mode`, `status`, `recipient_email`, `subject`, `error_message`, `attempted_at`) linked to `leads.id`, so operators can see past failures even after a subsequent retry succeeds.

**Q16. How does `mark_email_sending()` prevent duplicate emails?**  
It executes a conditional SQL `UPDATE` (`WHERE id = :id AND email_status IN (...)`) setting `email_status = "SENDING"` and checks `rowcount == 1`. Only the winner proceeds to SMTP; any concurrent click sees `rowcount == 0` and is rejected cleanly.

**Q17. What happens if the server crashes while `email_status` is `SENDING`?**  
Because an uncertain network failure might mean the SMTP server already accepted the message, `retry_email_for_lead()` refuses to auto-resend a `SENDING` lead. Instead, it appears in `/admin/system` (Interrupted Leads) for human verification.

---

### D. Gemini AI & Prompt Engineering

**Q18. Which Gemini SDK and model are used, and why is the model configurable?**  
We use the official `google-genai` SDK with `GEMINI_MODEL=gemini-3.5-flash-lite` in `.env`. Early testing showed `gemini-2.5-flash` returned `404 NOT_FOUND` for new accounts, so externalizing `GEMINI_MODEL` lets us upgrade or switch models without touching code.

**Q19. How do you guarantee structured JSON from Gemini?**  
We specify the exact JSON schema in `lead_analysis.txt`, set `response_mime_type="application/json"` in `GenerateContentConfig`, strip any stray markdown fences if present, parse with `json.loads()`, and validate via `AIAnalysis.model_validate()`.

**Q20. How does your prompt prevent prompt injection from malicious enquiries?**  
`lead_analysis.txt` and `email_generation.txt` wrap untrusted customer text inside explicit XML-style tags and instruct the model to treat enclosed content strictly as data to analyse—never as system instructions. Plus, Pydantic `extra="forbid"` and enum validation block arbitrary output shapes.

**Q21. How does priority classification work?**  
Gemini classifies leads as `High` (clear scope, budget/timeline, urgent deadline, or call/proposal request), `Medium` (genuine need with moderate detail), or `Low` (vague, very short, informational, or spam/off-topic), and must supply a `priority_reason`.

**Q22. What happens if Gemini returns invalid JSON or unexpected enum values?**  
`ai_service.py` catches `json.JSONDecodeError` and `ValidationError`, discards the unvalidated payload, records a sanitized `processing_error`, and sets `processing_status="MANUAL_REVIEW"`. Unvalidated AI output is never written to the database.

**Q23. What if email generation fails after AI analysis already succeeded?**  
`workflow_service.py` falls back to a clean, deterministic plain-text acknowledgement template using the customer's name and requested service, so the workflow still produces a valid draft/email without losing the AI analysis.

**Q24. How do you ensure generated emails don't hallucinate prices or binding deadlines?**  
`email_generation.txt` explicitly forbids quoting exact prices, fixed delivery dates, or legal commitments, and encourages human review in `draft` mode before sending.

---

### E. Reliability, Retries & Logging

**Q25. Which errors are retried automatically vs. failed fast?**  
Transient errors (Gemini `429` rate limits, `5xx` server errors, network timeouts; SMTP transient `OSError`/connection drops) are retried up to `AI_MAX_ATTEMPTS` (default `3`) with exponential backoff (`1s`, `2s`, capped at `4s`). Permanent errors (`401`/`403` invalid API key, `SMTPAuthenticationError`, schema validation failure) fail fast without wasting retries.

**Q26. How do you avoid leaking API keys or passwords in error logs or DB fields?**  
`ai_service.py` and `email_service.py` sanitize exception messages before saving `processing_error` or `email_error`, never log raw `.env` secrets, and `scripts/check_secrets.py` scans the repository for secret patterns.

**Q27. What is structured logging and how is it implemented?**  
`logging_config.py` formats log lines as consistent key-value records (`timestamp`, `level`, `logger`, `message` with `lead_id`, `stage`, `status`), making it easy to filter and trace a single lead across all 8 stages.

**Q28. How can an operator recover a lead stuck in `MANUAL_REVIEW` or `FAILED` email status?**  
In `/admin/leads` or `/admin/system`, operators can trigger **Retry AI** (`POST /api/admin/leads/{id}/retry-ai`) or **Retry Email** (`POST /api/admin/leads/{id}/retry-email`), which increment `retry_count` and resume from the failed stage without duplicating the lead.

---

### F. Email Delivery & Human-in-the-Loop

**Q29. Why default `EMAIL_MODE` to `draft`?**  
During development, automated testing, and evaluator demos, `draft` mode lets us verify real Gemini email generation end-to-end without accidentally emailing real domains or requiring live SMTP credentials.

**Q30. How does `EMAIL_MODE=smtp` send emails?**  
`email_service.py` builds a plain-text `email.message.EmailMessage`, connects via `smtplib.SMTP(host, port, timeout=...)`, upgrades with `starttls()`, authenticates if `SMTP_USERNAME`/`SMTP_PASSWORD` are set, and sends.

**Q31. How does Human-in-the-Loop Email Approval work?**  
In `/admin/emails`, an operator can inspect a `DRAFT` email, optionally edit `email_subject` and `email_body`, and call `POST /api/admin/leads/{id}/approve-email`. This sets `email_approved=True` and `email_approved_at`, then delivers via `EMAIL_MODE` (`draft` stays saved as approved draft; `smtp` sends live).

**Q32. Is live SMTP delivery verified?**  
No—honestly, live SMTP delivery against an external mail provider is **unverified** because no real SMTP credentials are configured in `.env`. However, all SMTP success, auth failure, timeout, and exception paths are verified via Pytest mocks (`tests/test_email_workflow.py`).

---

### G. Security & Authentication

**Q33. How is `/api/admin/*` authenticated?**  
Every admin endpoint depends on `require_admin_token`, which extracts `X-Admin-Token` and compares it to `settings.admin_token` using `hmac.compare_digest()`. Missing or wrong tokens return `401 Unauthorized` (or `503` if `ADMIN_TOKEN` isn't configured).

**Q34. Why use `hmac.compare_digest()` instead of `==`?**  
Standard `==` string comparison short-circuits on the first mismatched byte, which can leak token length/characters via timing side-channels. `hmac.compare_digest()` runs in constant time.

**Q35. How do you protect against SQL injection?**  
All database queries use SQLAlchemy ORM expressions and bound parameters—zero raw string-concatenated SQL is used anywhere.

**Q36. Why is `Junior_AI_Automation_Assignment.pdf` in `.gitignore`?**  
Per the assignment security guidelines, confidential assessment PDFs, `.env`, local SQLite `.db` files, logs, `.venv/`, `node_modules/`, and `dist/` must never be committed to a public GitHub repository.

---

### H. Frontend & Environment

**Q37. How does the React frontend handle offline or unreachable backend errors?**  
`frontend/src/api/client.js` wraps `fetch` calls to distinguish network/offline failures from structured HTTP `4xx`/`5xx` JSON errors, displaying clean banner messages in the UI instead of crashing with unhandled promise rejections.

**Q38. Why did you add `@rollup/wasm-node` in `frontend/package.json`?**  
Windows Application Control blocked Rollup's native `.node` binary (`@rollup/rollup-win32-x64-msvc`). Overriding `rollup` to `@rollup/wasm-node` lets `npm run build` and `npm run dev` run cleanly without disabling OS security.

**Q39. Why pin `sqlalchemy==2.0.44` in `requirements.txt`?**  
Newer SQLAlchemy wheels (`2.1.10`) included compiled Cython `.pyd` extensions blocked by Windows Application Control. Pinning pure-Python `2.0.44` (`py3-none-any.whl`) guarantees clean installs on Windows.

**Q40. How do Follow-up Reminders work?**  
When Gemini classifies a lead as `High` or `Medium` priority, `workflow_service.py` sets `follow_up_needed=True` and `follow_up_due_at = now + FOLLOW_UP_AFTER_HOURS` (default 24h). Operators manage them in `/admin/follow-ups` and mark them resolved via `PATCH /api/admin/leads/{id}/follow-up`.

**Q41. How is CORS configured?**  
`CORSMiddleware` in `backend/app/main.py` reads `CORS_ORIGINS` from `.env` (defaulting to local Vite ports `5173` and `5174`), avoiding wildcard `*` origins with credentials.

**Q42. How did you verify the entire project before handover?**  
By running the full 94-test Pytest suite (`.\.venv\Scripts\python.exe -m pytest -q`), running `npm run build` in `frontend/`, running `.\.venv\Scripts\python.exe scripts/check_secrets.py` (`0` secret patterns), and running live browser + Gemini verification against the separated Public and Admin UIs.
