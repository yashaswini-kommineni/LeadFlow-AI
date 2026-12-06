# Phase 4 Learning & Handover Report

**Phase:** Phase 4 — Email Generation, SMTP Integration, Draft Mode, Attempt History & Workflow Orchestration
**Project:** LeadFlow AI — AI-Powered Business Lead Management & Automated Follow-up System

---

## 1. Implementation Summary

Phase 4 completed the automated email and end-to-end workflow pipeline:
- Extended `Settings` (`backend/app/core/config.py`) and `.env.example` with company and SMTP/draft configuration (`COMPANY_NAME`, `COMPANY_EMAIL`, `EMAIL_MODE`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_TLS`, `SMTP_USE_SSL`, `SMTP_TIMEOUT_SECONDS`).
- Extended `EmailStatus` (`PENDING`, `DRAFT`, `SENDING`, `SENT`, `FAILED`) in `backend/app/core/constants.py`.
- Added the `EmailAttempt` ORM model (`backend/app/models/email_attempt.py`) and safe SQLite schema compatibility check in `backend/app/core/database.py` so existing Phase 2/3 records are preserved.
- Implemented deterministic, plain-text, personalised email generation, header-injection prevention, and Python `smtplib` + `EmailMessage` delivery in `backend/app/services/email_service.py`.
- Created `backend/app/services/workflow_service.py` orchestrating all stages from submission to final email status update using short DB transactions.
- Updated `LeadResponse` and added `GET /api/leads/{lead_id}/email-attempts` in `backend/app/api/leads.py`.
- Verified with **73 passing Pytest tests** and **live end-to-end draft verification** on port `8010`.

---

## 2. Created and Modified Files

- **Created:** `backend/app/models/email_attempt.py`, `backend/app/services/email_service.py`, `backend/app/services/workflow_service.py`, `tests/test_email_workflow.py`, `docs/EMAIL_INTEGRATION.md`, `docs/WORKFLOW_TEST_EVIDENCE.md`, `docs/PHASE_4_REPORT.md`.
- **Modified:** `.env.example`, `backend/app/core/config.py`, `backend/app/core/constants.py`, `backend/app/core/database.py`, `backend/app/models/__init__.py`, `backend/app/models/lead.py`, `backend/app/schemas/__init__.py`, `backend/app/schemas/lead.py`, `backend/app/services/lead_service.py`, `backend/app/api/leads.py`, `tests/test_leads.py`, `tests/test_ai_analysis.py`, `README.md`, `docs/ARCHITECTURE.md`, `docs/REQUIREMENTS_TRACKER.md`.

---

## 3. Purpose of Every New/Updated File

- **`backend/app/models/email_attempt.py`**: Stores an immutable audit log of every draft or SMTP delivery attempt (`lead_id` FK, `attempted_at`, `delivery_mode`, `outcome`, sanitized `error_message`).
- **`backend/app/services/email_service.py`**: Generates safe, personalised plain-text emails from validated lead + AI data, prevents header injection, and sends via `smtplib`.
- **`backend/app/services/workflow_service.py`**: Coordinates validation -> duplicate check -> DB save -> AI analysis -> email generation -> draft/SMTP delivery -> status & attempt updates.
- **`backend/app/core/database.py`**: Adds `_ensure_sqlite_schema_compatibility()` so existing SQLite databases gain new columns without dropping data.
- **`tests/test_email_workflow.py`**: 21 isolated tests covering templates, draft mode, mocked SMTP success/failures, header injection, spam safety, DB failures before/after SMTP, and legacy compatibility.

---

## 4. Important Code Explained in Execution Order

1. **`POST /api/leads` (`api/leads.py`)**: Receives `LeadCreate` (Pydantic validates), injects `db`, `analyzer`, `email_sender`, and `app_settings`, and calls `process_lead_submission(...)`.
2. **`create_lead()` (`lead_service.py`)**: Checks SHA-256 `duplicate_fingerprint` (`409` if duplicate) and commits the original lead (`PENDING`, `PENDING`).
3. **`mark_lead_analyzing()` -> `analyzer()` -> `save_lead_analysis()` / `mark_lead_manual_review()`**: Runs Gemini outside any open DB transaction and commits `ANALYZED` or `MANUAL_REVIEW`.
4. **`generate_acknowledgement_email()` (`email_service.py`)**: Validates headers with `sanitize_header_value()`, chooses category-appropriate next steps, falls back safely on `MANUAL_REVIEW`, and builds a plain-text subject and body without exposing internal priority labels or making unguaranteed commitments.
5. **`save_generated_email()`**: Commits `email_subject` and `email_body` to `leads`.
6. **Delivery Branch (`workflow_service.py`)**:
   - If `EMAIL_MODE != "smtp"` OR `lead_category == "Spam or Irrelevant"`: calls `mark_email_draft()` (`email_status="DRAFT"`, records `EmailAttempt(delivery_mode="draft", outcome="DRAFT")`).
   - If `EMAIL_MODE == "smtp"` (non-spam): calls `mark_email_sending()` (`email_status="SENDING"`), releases DB lock, calls `email_sender(...)`, and then commits `mark_email_sent()` (`SENT`) or `mark_email_failed()` (`FAILED`).

---

## 5–14. Core Concepts Explained Simply

- **5. SMTP (Simple Mail Transfer Protocol):** The standard internet protocol used to send outgoing emails from an application to a mail relay server (e.g., `smtp.gmail.com`).
- **6. TLS vs SSL:** `SMTP_USE_SSL` (port `465`) encrypts the connection from the very first byte (`smtplib.SMTP_SSL`). `SMTP_USE_TLS` (port `587`) connects in plain text first and upgrades to encrypted TLS via `STARTTLS` before sending credentials.
- **7. `EmailMessage` and `smtplib`:** `email.message.EmailMessage` constructs standards-compliant RFC 5322 email headers and plain-text body; `smtplib` handles the TCP/TLS handshake, authentication (`server.login`), and transmission (`server.send_message`).
- **8. Template-Based Email Generation:** Instead of asking an LLM to write free-form emails (which risks hallucinated prices or dates), we use deterministic Python templates populated with validated AI fields (`summary`, `primary_requirements`, `requested_service`).
- **9. Workflow Orchestration:** `workflow_service.py` chains all stages in plain Python so one `POST /api/leads` call runs the entire pipeline without Celery, Redis, or n8n.
- **10. Short DB Transactions:** We commit before and after external network calls (Gemini and SMTP) so SQLite is never locked waiting for slow network responses.
- **11. Email Attempt History (`email_attempts`):** Tracks every draft or SMTP attempt over time with a foreign key to `leads.id`, supporting troubleshooting and future retries.
- **12. Email Failure Handling:** SMTP errors (`SMTPAuthenticationError`, `SMTPConnectError`, `SMTPRecipientsRefused`, `TimeoutError`, `OSError`) are caught and mapped to sanitized messages; the lead, AI analysis, and generated email remain safely stored.
- **13. AI Status vs Email Status:** `processing_status` tracks AI analysis (`PENDING -> ANALYZING -> ANALYZED / MANUAL_REVIEW`); `email_status` tracks email delivery (`PENDING -> DRAFT` or `PENDING -> SENDING -> SENT / FAILED`). Keeping them separate ensures a failed email never erases valid AI analysis.
- **14. Draft vs SMTP Acceptance vs Inbox Delivery:** `DRAFT` means saved locally for review; `SENT` (SMTP acceptance) means the mail server accepted the message (`250 OK`), NOT that it is guaranteed to land in the recipient's inbox (spam filters or bounces can still occur). If DB fails *after* SMTP accepts, the lead stays in `SENDING` and returns `503` (uncertain outcome) so we don't blindly double-send.

---

## 15. Actual Test Evidence

- **Pytest (`.\.venv\Scripts\python.exe -m pytest -v`):** **73 passed, 0 failed, 0 skipped, 0 warnings** (`3` health, `15` lead capture/DB, `34` AI analysis, `21` email/workflow).
- **Live Verification (Port `8010`, `EMAIL_MODE=draft`):** 3 varied fictional enquiries -> `201`, `ANALYZED`, `DRAFT`, `1` attempt each; duplicate -> `409`; invalid -> `422`; legacy record -> intact.
- **Live SMTP Delivery:** Unverified (no live SMTP credentials configured; tested via controlled mocks).

---

## 16. Challenges and Solutions

1. **API key found in `.env.example` working tree during Phase 4 audit:** Moved immediately to git-ignored `.env` and restored `.env.example` to placeholder before committing.
2. **Existing `tests/test_ai_analysis.py` patched `api.leads.save_lead_analysis`:** Updated patch target to `workflow_service.save_lead_analysis` after moving orchestration into `workflow_service.py`.

---

## 17. Assignment Compliance

- **Module 3 (Automated Email Integration):** Template personalisation, draft/SMTP modes, non-committal guardrails, failure handling, and attempt tracking implemented (`live SMTP` unverified due to no credentials).
- **Module 4 (Database Integration):** All required fields + `email_attempts` table + email status updates implemented and verified.
- **Module 5 (Workflow Automation):** Single submission triggers the complete 8-stage pipeline end-to-end with traceability and zero silent data loss.
- **Module 6 (`M6-S6` Email Delivery Failure):** Implemented and tested with mocks.

---

## 18. Technical Interview Questions & Answers (20)

1. **Why use deterministic templates instead of LLM-generated email bodies?** Templates guarantee the email never invents prices, discounts, or delivery dates and never leaks internal priority labels.
2. **What is the difference between `EMAIL_MODE=draft` and `EMAIL_MODE=smtp`?** `draft` saves the email in SQLite for review without network calls; `smtp` transmits via `smtplib`.
3. **Why keep `processing_status` and `email_status` separate?** So an email failure never overwrites or hides a successful AI analysis.
4. **What is email header injection and how do you prevent it?** Attackers inject `\r` or `\n` (e.g., `\r\nBcc:...`) into names/subjects; `sanitize_header_value()` rejects CR, LF, and NUL characters.
5. **Why never auto-send SMTP emails for `Spam or Irrelevant` leads?** Replying to spam wastes quota, risks domain reputation, and can confirm active addresses to spammers.
6. **What happens if AI analysis fails (`MANUAL_REVIEW`)?** The email service generates a safe acknowledgement using the customer's original `service_required` and `enquiry_description` without inventing AI insights.
7. **Why not hold a SQLite transaction open during `smtplib.SMTP`?** Network calls can take seconds or time out; holding a SQLite write lock would block other requests.
8. **Why record `SENDING` before calling SMTP?** If the server crashes or DB fails after SMTP accepts, `SENDING` flags an uncertain delivery for manual reconciliation instead of silently losing state.
9. **Why not auto-retry when DB fails after SMTP acceptance?** Because SMTP already accepted the message; retrying automatically could send duplicate emails to the customer.
10. **Does `SENT` guarantee the customer received the email in their inbox?** No—it means the SMTP server accepted the message for delivery; spam filters or downstream bounces can still occur.
11. **What is the difference between `SMTP_USE_TLS` and `SMTP_USE_SSL`?** `SMTP_USE_SSL` wraps the socket in SSL from the start (port 465); `SMTP_USE_TLS` upgrades a plain connection using `STARTTLS` (port 587).
12. **Why add an `email_attempts` table instead of just `email_status` on `leads`?** A lead can have multiple attempts over time (especially with future retries); a child table with a foreign key preserves full history.
13. **Why does `Base.metadata.create_all()` not add new columns to existing tables?** `create_all()` only creates missing tables; `_ensure_sqlite_schema_compatibility()` safely adds missing columns without deleting data.
14. **How does `POST /api/leads` behave if `mark_email_sending()` fails before SMTP?** It returns `503` and never calls `email_sender()`.
15. **How do you test SMTP failures without a real mail server?** By injecting a mock `email_sender` or patching `smtplib.SMTP` to raise `SMTPAuthenticationError`, `SMTPConnectError`, `TimeoutError`, etc.
16. **Why use `EmailMessage` instead of concatenating raw email strings?** `EmailMessage` handles MIME formatting, UTF-8 encoding, and headers safely.
17. **Why is `EMAIL_MODE=draft` the default?** Safe by default—prevents accidental emails to test or real addresses during development.
18. **How are internal priority labels (`High`/`Medium`/`Low`) handled in emails?** They are never printed in the email body; high-priority leads only receive a polite consultation invitation.
19. **What does `GET /api/leads/{id}/email-attempts` return?** A chronological list of draft/SMTP attempts (`id`, `lead_id`, `attempted_at`, `delivery_mode`, `outcome`, `error_message`).
20. **What remains for Phases 5–8?** Full retry/approval workflows, React + Vite UI, dashboard/reminders/logging optional features, final audit, screenshots, and demo video.

---

## 19. Manual Verification Instructions

```powershell
# 1. Run all 73 automated tests
.\.venv\Scripts\python.exe -m pytest -v

# 2. Start server in safe draft mode on port 8010
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010

# 3. Submit a lead via http://127.0.0.1:8010/docs -> verify processing_status=ANALYZED, email_status=DRAFT
# 4. Call GET /api/leads/{id}/email-attempts -> verify 1 DRAFT attempt recorded
```

---

## 20. Remaining Limitations & Pending Requirements

- Live SMTP delivery is unverified without real SMTP credentials.
- Controlled retry (`POST /api/leads/{id}/retry`) and human approval (`POST /api/leads/{id}/approve-email`) belong to Phases 5–6.
- React + Vite frontend belongs to Phase 6.
