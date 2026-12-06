# Requirements Traceability Matrix

This matrix maps every mandatory requirement, acceptance criterion, error scenario, and deliverable from `Junior_AI_Automation_Assignment.pdf` to its proposed implementation and current verification status.

**Status Legend:**
- `PENDING` — Not yet implemented (scheduled for Phases 2–8).
- `IN_PROGRESS` — Partially implemented in Phase 1.
- `IMPLEMENTED` — Implemented and verified with tests.

---

## Module 1: Lead Capture and API Integration (PDF Page 3)

| Req ID | Module | Original Requirement / Acceptance Criterion | Proposed Implementation | Source File / PDF Page | Status | Testing Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M1-R1 | Module 1 | Provide a lead submission interface (web form, HTTP API endpoint, or both). | `POST /api/leads` FastAPI endpoint (implemented); React form planned for Phase 6. | PDF p.3; `backend/app/api/leads.py` | IMPLEMENTED (API endpoint) | `tests/test_leads.py` |
| M1-R2 | Module 1 | Accept fields: customer name, email address, company name, service required, enquiry description. | Pydantic `LeadCreate` schema in `backend/app/schemas/lead.py`. | PDF p.3; `backend/app/schemas/lead.py` | IMPLEMENTED | `tests/test_leads.py` |
| M1-R3 | Module 1 | Validate all incoming data before further processing (required fields, email format, length limits). | Pydantic field validators (`EmailStr`, min/max lengths, non-empty stripped strings, `ServiceCategory` enum). | PDF p.3; `backend/app/schemas/lead.py` | IMPLEMENTED | `tests/test_leads.py` (8 validation cases) |
| M1-R4 | Module 1 | Return clear, meaningful responses for successful and failed submissions. | `201` (`LeadResponse`), `422` (field errors), `409` (duplicate), `503` (DB failure). | PDF p.3; `backend/app/api/leads.py` | IMPLEMENTED | `tests/test_leads.py` + live check |
| M1-R5 | Module 1 | Receive and process submitted data using Python or Node.js. | Python 3.14 + FastAPI + SQLAlchemy backend. | PDF p.3; `backend/app/main.py` | IMPLEMENTED | `tests/test_health.py`, `tests/test_leads.py` |
| M1-AC1 | Module 1 | Valid submission is accepted and passed into the workflow. | `POST /api/leads` triggers the complete end-to-end `workflow_service.process_lead_submission()`. | PDF p.3; `backend/app/services/workflow_service.py` | IMPLEMENTED | `tests/test_email_workflow.py` + live check |
| M1-AC2 | Module 1 | Invalid submission is rejected with descriptive message and not processed further. | FastAPI/Pydantic rejects (`422`) before DB, AI, or email calls. | PDF p.3; `backend/app/schemas/lead.py` | IMPLEMENTED | `tests/test_leads.py` (0 DB rows verified) |
| M1-AC3 | Module 1 | Endpoint behaviour (inputs, outputs, status codes) is documented. | Swagger `/docs` + `README.md` + `docs/ARCHITECTURE.md`. | PDF p.3 | IMPLEMENTED (Health + Lead endpoints) | `tests/test_health.py` + `/docs` |

---

## Module 2: AI-Powered Lead Analysis (PDF Pages 3–4)

| Req ID | Module | Original Requirement / Acceptance Criterion | Proposed Implementation | Source File / PDF Page | Status | Testing Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M2-R1 | Module 2 | Integrate an LLM through a hosted API or locally hosted model. | Google Gemini API via official `google-genai` SDK (`gemini-3.5-flash-lite`). | PDF p.3; `backend/app/services/ai_service.py` | IMPLEMENTED | `tests/test_ai_analysis.py` + `docs/AI_TEST_EVIDENCE.md` |
| M2-R2 | Module 2 | AI understands enquiry and identifies requested service. | Prompt + structured JSON field `requested_service` mapped to `ServiceCategory`. | PDF p.3; `backend/app/prompts/lead_analysis.txt` | IMPLEMENTED | `docs/AI_TEST_EVIDENCE.md` (10 live runs) |
| M2-R3 | Module 2 | AI categorises lead and assigns priority (`High`, `Medium`, `Low`). | Structured JSON fields `lead_category` (`LeadCategory`), `priority` (`LeadPriority`), `priority_reason`. | PDF p.3; `backend/app/schemas/ai.py` | IMPLEMENTED | `tests/test_ai_analysis.py` + `docs/AI_TEST_EVIDENCE.md` |
| M2-R4 | Module 2 | AI identifies primary requirements and generates a short summary. | Structured JSON fields `primary_requirements` (list) and `summary` (string). | PDF p.3; `backend/app/schemas/ai.py` | IMPLEMENTED | `docs/AI_TEST_EVIDENCE.md` |
| M2-R5 | Module 2 | AI response follows a structured JSON format that you define. | `response_mime_type="application/json"` + `_gemini_response_schema()` + Pydantic `AIAnalysis`. | PDF p.3–4; `backend/app/schemas/ai.py` | IMPLEMENTED | `tests/test_ai_analysis.py` |
| M2-R6 | Module 2 | Define and document priority criteria and category list. | Documented in `docs/AI_CLASSIFICATION_POLICY.md`, `README.md`, and prompt file. | PDF p.3; `docs/AI_CLASSIFICATION_POLICY.md` | IMPLEMENTED | — |
| M2-R7 | Module 2 | Prompts stored in repository and explainable. | Version-controlled system prompt in `backend/app/prompts/lead_analysis.txt`. | PDF p.4; `backend/app/prompts/lead_analysis.txt` | IMPLEMENTED | `tests/test_ai_analysis.py` |
| M2-R8 | Module 2 | AI output parsed and validated before use anywhere else. | Strict `json.loads` + `AIAnalysis.model_validate` (`extra="forbid"`) before DB update. | PDF p.4; `backend/app/services/ai_service.py` | IMPLEMENTED | `tests/test_ai_analysis.py` |
| M2-AC1 | Module 2 | Structured output produced consistently for varied, vague, short, off-topic enquiries. | Verified across 10 varied live enquiries (clear, vague, short, spam, prompt injection). | PDF p.4; `docs/AI_TEST_EVIDENCE.md` | IMPLEMENTED | `docs/AI_TEST_EVIDENCE.md` (10/10) |
| M2-AC2 | Module 2 | Priority decisions are defensible and consistent with documented criteria. | Explicit rubric in prompt + `priority_reason` stored per lead (9/10 exact match, 1 minor tie-break note). | PDF p.4; `docs/AI_TEST_EVIDENCE.md` | IMPLEMENTED | `docs/AI_TEST_EVIDENCE.md` |
| M2-AC3 | Module 2 | Malformed or incomplete AI output never reaches database unchecked. | Validation gate rejects malformed/extra/invalid JSON and flags lead `MANUAL_REVIEW`. | PDF p.4; `backend/app/services/ai_service.py` | IMPLEMENTED | `tests/test_ai_analysis.py` |

---

## Module 3: Automated Email Integration (PDF Pages 4–5)

| Req ID | Module | Original Requirement / Acceptance Criterion | Proposed Implementation | Source File / PDF Page | Status | Testing Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M3-R1 | Module 3 | Integrate an email service or SMTP. | Python `smtplib` + `EmailMessage` with configurable `EMAIL_MODE` (`draft` or `smtp`). | PDF p.4; `backend/app/services/email_service.py` | IMPLEMENTED (Mock-verified SMTP; live draft verified) | `tests/test_email_workflow.py` |
| M3-R2 | Module 3 | Personalised acknowledgement email including customer name and enquiry reference. | Plain-text template populated with customer name, company, service, and summary/excerpt. | PDF p.4; `backend/app/services/email_service.py` | IMPLEMENTED | `tests/test_email_workflow.py` + live check |
| M3-R3 | Module 3 | Suitable response based on nature of enquiry (acknowledging requirement + next steps). | Category-specific next steps + bulleted `primary_requirements` acknowledgement. | PDF p.4; `backend/app/services/email_service.py` | IMPLEMENTED | `tests/test_email_workflow.py` |
| M3-R4 | Module 3 | Send automatically or generate ready-to-review draft; state approach clearly. | Configurable `EMAIL_MODE` (`draft` default, `smtp` supported), documented in `README.md` and `docs/EMAIL_INTEGRATION.md`. | PDF p.4; `docs/EMAIL_INTEGRATION.md` | IMPLEMENTED | `tests/test_email_workflow.py` + live check |
| M3-R5 | Module 3 | Handle email failures properly and record outcome of every delivery attempt. | Catch `smtplib.SMTPException`/timeout/network errors; update `email_status` and insert `EmailAttempt`. | PDF p.4; `backend/app/models/email_attempt.py` | IMPLEMENTED | `tests/test_email_workflow.py` |
| M3-R6 | Module 3 | Email content must not make unguaranteed commitments (exact prices, delivery dates). | Deterministic templates prohibit prices/dates and add explicit disclaimer. | PDF p.5; `backend/app/services/email_service.py` | IMPLEMENTED | `tests/test_email_workflow.py` + `docs/WORKFLOW_TEST_EVIDENCE.md` |
| M3-AC1 | Module 3 | Emails are personalised and relevant to the enquiry, not generic. | Verified across all 6 lead categories and 3 live enquiries. | PDF p.5 | IMPLEMENTED | `tests/test_email_workflow.py` + `docs/WORKFLOW_TEST_EVIDENCE.md` |
| M3-AC2 | Module 3 | Failed delivery does not crash the workflow or cause lead loss. | Lead & AI analysis remain saved; `email_status=FAILED` recorded. | PDF p.5 | IMPLEMENTED | `tests/test_email_workflow.py` |
| M3-AC3 | Module 3 | Outcome of each email attempt is visible in stored lead record. | `email_status`, `email_error`, and `email_attempts` table persisted in SQLite. | PDF p.5 | IMPLEMENTED | `tests/test_email_workflow.py` |

---

## Module 4: Database Integration (PDF Page 5)

| Req ID | Module | Original Requirement / Acceptance Criterion | Proposed Implementation | Source File / PDF Page | Status | Testing Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M4-R1 | Module 4 | Use SQLite, MySQL, PostgreSQL, or other suitable database. | SQLite with SQLAlchemy 2.0 ORM (`leadflow.db`). | PDF p.5; `backend/app/core/database.py` | IMPLEMENTED | `tests/test_leads.py` |
| M4-R2 | Module 4 | Appropriate schema with suitable data types, primary key, and constraints. | `leads` table with integer PK, NOT NULL constraints, indexed email, unique `duplicate_fingerprint`. | PDF p.5; `backend/app/models/lead.py` | IMPLEMENTED | `tests/test_leads.py` |
| M4-R3 | Module 4 | Store all 10 required fields (Lead ID, Customer name, Email, Company name, Original enquiry, Service category, AI summary, Priority, Timestamp, Email status). | All 10 required fields + `email_attempts` history populated end-to-end. | PDF p.5; `backend/app/models/lead.py` | IMPLEMENTED | `tests/test_email_workflow.py` + live check |
| M4-R4 | Module 4 | Update email status after each delivery attempt. | Explicit DB commit (`DRAFT`, `SENDING`, `SENT`, `FAILED`) + `EmailAttempt` row. | PDF p.5; `backend/app/services/lead_service.py` | IMPLEMENTED | `tests/test_email_workflow.py` |
| M4-R5 | Module 4 | Provide a way to view stored leads (query script, API endpoint, or view). | Protected `GET /api/admin/leads`, `GET /api/admin/leads/{id}`, `GET /api/admin/leads/{id}/email-attempts` + React Admin Dashboard. | PDF p.5; `backend/app/api/admin.py` | IMPLEMENTED | `tests/test_phase6b_security_and_admin.py` |
| M4-AC1 | Module 4 | Every successfully processed lead is stored with its AI analysis. | Verified end-to-end in Pytest and live runs. | PDF p.5 | IMPLEMENTED | `tests/test_email_workflow.py` + `docs/WORKFLOW_TEST_EVIDENCE.md` |
| M4-AC2 | Module 4 | Schema is documented and design choices explainable. | Documented in `docs/ARCHITECTURE.md`, `README.md`, and `docs/PHASE_2_REPORT.md`. | PDF p.5 | IMPLEMENTED | — |
| M4-AC3 | Module 4 | Data integrity protected against duplicate records. | SHA-256 `duplicate_fingerprint` + DB unique constraint + `409` handling. | PDF p.5; `backend/app/services/lead_service.py` | IMPLEMENTED | `tests/test_leads.py` (tests 9 & 17) |

---

## Module 5: Workflow Automation (PDF Page 6)

| Req ID | Module | Original Requirement / Acceptance Criterion | Proposed Implementation | Source File / PDF Page | Status | Testing Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M5-R1 | Module 5 | Workflow runs end-to-end from a single submission with minimal manual intervention. | `workflow_service.process_lead_submission()` executes all 8 stages sequentially. | PDF p.6; `backend/app/services/workflow_service.py` | IMPLEMENTED | `tests/test_email_workflow.py` + live check |
| M5-R2 | Module 5 | Outcome of each stage is traceable (status fields or logs). | `processing_status` + `email_status` + `email_attempts` table. | PDF p.6; `backend/app/models/email_attempt.py` | IMPLEMENTED | `tests/test_email_workflow.py` |
| M5-R3 | Module 5 | Failure at any stage handled deliberately without silent data loss. | Short transactions + `MANUAL_REVIEW` / `FAILED` / `SENDING` uncertain handling. | PDF p.6; `backend/app/services/workflow_service.py` | IMPLEMENTED | `tests/test_email_workflow.py` |
| M5-R4 | Module 5 | Provide architecture/workflow diagram matching implementation. | Mermaid diagrams in `docs/ARCHITECTURE.md` and `README.md`. | PDF p.6 | IMPLEMENTED | — |
| M5-AC1 | Module 5 | One submission triggers complete sequence without further action. | End-to-end integration test on `POST /api/leads`. | PDF p.6 | IMPLEMENTED | `tests/test_email_workflow.py` + `docs/WORKFLOW_TEST_EVIDENCE.md` |
| M5-AC2 | Module 5 | Diagram, README, and actual behaviour are consistent. | Verified across backend and React frontend; final submission audit in Phase 7/8. | PDF p.6 | IMPLEMENTED | `tests/` + `npm run build` |

---

## Module 6: Error Handling and Reliability (PDF Pages 6–7)

| Req ID | Module | Error Scenario / Acceptance Criterion | Proposed Implementation | Source File / PDF Page | Status | Testing Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M6-S1 | Module 6 | Invalid input (rejected, nothing stored, no AI/email call). | Pydantic validation rejects at API boundary (`422`); 0 DB rows verified. | PDF p.6; `backend/app/schemas/lead.py` | IMPLEMENTED | `tests/test_leads.py` |
| M6-S2 | Module 6 | Missing customer information (missing/empty fields identified specifically). | Pydantic error details list exact missing/empty fields (`loc`). | PDF p.6; `backend/app/schemas/lead.py` | IMPLEMENTED | `tests/test_leads.py` |
| M6-S3 | Module 6 | LLM or API failure (timeouts, rate limits, auth errors, unavailability; lead not lost, graceful fallback). | Lead already committed; fallback updates `processing_status="MANUAL_REVIEW"` with sanitized `processing_error`. | PDF p.7; `backend/app/services/ai_service.py` | IMPLEMENTED | `tests/test_ai_analysis.py` |
| M6-S4 | Module 6 | Invalid AI-generated JSON (detected, recovers/falls back, unvalidated output never stored). | Strict Pydantic validation (`AIAnalysis`); malformed/extra output discarded and lead flagged `MANUAL_REVIEW`. | PDF p.7; `backend/app/services/ai_service.py` | IMPLEMENTED | `tests/test_ai_analysis.py` |
| M6-S5 | Module 6 | Database connection failure (no crash, no false success, no silent drop). | `db.rollback()` + `DatabaseOperationError` -> HTTP `503` with retry message. | PDF p.7; `backend/app/services/lead_service.py` | IMPLEMENTED | `tests/test_leads.py` (test 14) |
| M6-S6 | Module 6 | Email delivery failure (recorded in email status; lead & analysis remain stored and retriable). | `email_status="FAILED"` + `email_error` + `EmailAttempt` saved; lead & AI preserved. | PDF p.7; `backend/app/services/email_service.py` | IMPLEMENTED (Mock-verified) | `tests/test_email_workflow.py` |
| M6-S7 | Module 6 | Duplicate lead submissions (detected using documented rule; duplicate records/emails avoided). | SHA-256 `duplicate_fingerprint` + DB unique constraint + HTTP `409`; skips AI & email. | PDF p.7; `backend/app/services/lead_service.py` | IMPLEMENTED | `tests/test_email_workflow.py` + live check |
| M6-AC1 | Module 6 | Each scenario tested with evidence (test output, logs, screenshots). | All 7 scenarios verified in Pytest (81 tests) and documented in `docs/RELIABILITY_TEST_EVIDENCE.md`. | PDF p.7; `docs/RELIABILITY_TEST_EVIDENCE.md` | IMPLEMENTED (Automated tests; screenshots in Phase 7/8) | `tests/` + `docs/RELIABILITY_TEST_EVIDENCE.md` |
| M6-AC2 | Module 6 | Fallback mechanisms explained clearly and trade-offs understood. | Documented in `docs/RELIABILITY_DESIGN.md`, `README.md`, and `docs/PHASE_5_REPORT.md`. | PDF p.7; `docs/RELIABILITY_DESIGN.md` | IMPLEMENTED | — |

---

## Deliverables & Security (PDF Pages 9–13)

| Req ID | Category | Deliverable / Guideline | Proposed Implementation | Source File / PDF Page | Status | Testing Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| DEL-01 | Deliverable | Complete source code organised logically. | Modular `backend/`, `frontend/`, `tests/`, `docs/`. | PDF p.9 | IMPLEMENTED | Verified structure |
| DEL-02 | Deliverable | GitHub repository link with meaningful commit history. | Local Git history complete across Phases 1–8; user pushes to GitHub remote. | PDF p.9 | READY_FOR_PUSH | `git log --oneline` |
| DEL-03 | Deliverable | `README.md` with setup, run instructions, config, decisions, assumptions, mocks, error handling. | Final evaluator-ready `README.md` completed in Phase 8. | PDF p.9 | IMPLEMENTED | Verified against codebase |
| DEL-04 | Deliverable | Architecture / workflow diagram. | Mermaid diagrams in `docs/ARCHITECTURE.md` & `README.md`. | PDF p.9 | IMPLEMENTED | Consistent with code |
| DEL-05 | Deliverable | Database schema documented. | `leads` and `email_attempts` documented in `docs/ARCHITECTURE.md` & `README.md`. | PDF p.9 | IMPLEMENTED | Matches ORM models |
| DEL-06 | Deliverable | API documentation (inputs, outputs, error responses). | FastAPI Swagger `/docs`, `README.md`, and `docs/ARCHITECTURE.md`. | PDF p.9 | IMPLEMENTED | `tests/test_health.py`, `tests/test_leads.py`, `tests/test_admin_security.py` |
| DEL-07 | Deliverable | Screenshots of successful executions and error scenarios. | Capture guide created in `docs/SCREENSHOT_CAPTURE_GUIDE.md`; user captures into `screenshots/`. | PDF p.9 | GUIDE_READY (User Capture Pending) | — |
| DEL-08 | Deliverable | Demonstration video (3–5 minutes). | Script prepared in `docs/DEMO_VIDEO_SCRIPT.md`; user records 3–5 min demo. | PDF p.9 | SCRIPT_READY (User Recording Pending) | — |
| DEL-09 | Deliverable | Challenges and solutions written explanation. | Dedicated `docs/CHALLENGES_AND_SOLUTIONS.md` + `README.md` summary. | PDF p.9 | IMPLEMENTED | Verified against project history |
| DEL-10 | Deliverable | `.env.example` listing all required env vars without real values. | Created in root directory with safe placeholders. | PDF p.10 | IMPLEMENTED | Verified via `scripts/check_secrets.py` |
| SEC-01 | Security | No hardcoded secrets, `.env` and confidential PDF excluded via `.gitignore`. | `.gitignore` excludes `.env`, `.venv/`, `*.db`, `logs/`, `Junior_AI_Automation_Assignment.pdf`. | PDF p.12–13 | IMPLEMENTED | `scripts/check_secrets.py` (`0` patterns) |
