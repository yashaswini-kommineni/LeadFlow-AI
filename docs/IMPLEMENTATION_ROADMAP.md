# Implementation Roadmap (Compressed 1.5-Day Plan)

This roadmap adapts the assignment's 3-day suggestion into a focused **1.5-day execution plan**, prioritising all **6 mandatory modules** before optional features.

---

## Schedule Overview

| Phase | Target Window | Focus | Dependencies |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Day 1 — Block 1 (2 hrs) | Foundation and architecture | None |
| **Phase 2** | Day 1 — Block 2 (2.5 hrs) | Lead capture, validation, and database integration | Phase 1 |
| **Phase 3** | Day 1 — Block 3 (2.5 hrs) | Gemini AI integration and structured output validation | Phase 2 |
| **Phase 4** | Day 1 — Block 4 (2 hrs) | Email integration and complete workflow automation | Phase 3 |
| **Phase 5** | Day 2 — Block 1 (2 hrs) | Error handling and reliability (all 7 Module 6 scenarios) | Phase 4 |
| **Phase 6** | Day 2 — Block 2 (2 hrs) | Frontend (React + Vite) and selected optional features | Phase 5 |
| **Phase 7** | Day 2 — Block 3 (1.5 hrs) | Testing (10+ varied enquiries), security audit, and bug fixing | Phase 6 |
| **Phase 8** | Day 2 — Block 4 (1.5 hrs) | Documentation, screenshots, demo video, and final submission | Phase 7 |

---

## Phase Details & Acceptance Criteria

### Phase 1: Foundation and Architecture *(Current Phase)*
- **Scope:** Assignment analysis, requirements tracker, architecture & roadmap docs, folder structure, `.gitignore`, `.env.example`, Python `.venv`, minimal FastAPI app (`GET /`, `GET /health`, `/docs`), initial Pytest verification, Git init.
- **Acceptance Criteria:**
  - `GET /` and `GET /health` return HTTP 200 with expected JSON.
  - Swagger `/docs` is accessible.
  - Automated health tests pass via `python -m pytest`.
  - No secrets or confidential PDF staged in Git.

### Phase 2: Lead Capture, Validation and Database Integration
- **Dependencies:** Phase 1.
- **Scope:** SQLAlchemy `Lead` model and SQLite setup; Pydantic `LeadCreate` and `LeadResponse` schemas; `POST /api/leads` (persist valid lead with `pending` status + duplicate detection), `GET /api/leads`, `GET /api/leads/{id}`.
- **Acceptance Criteria:**
  - Invalid/missing inputs return HTTP 422 and do not write to SQLite.
  - Valid leads persist with all required fields and `pending` status.
  - Duplicate submissions are detected and rejected cleanly.

### Phase 3: Gemini AI Integration and Structured Output Validation
- **Dependencies:** Phase 2.
- **Scope:** Version-controlled prompt in `backend/app/prompts/`; Gemini service using `google-genai` SDK; Pydantic validation of AI JSON (`LeadAnalysisSchema`); documented service list and High/Medium/Low priority rubric.
- **Acceptance Criteria:**
  - Valid enquiries produce validated JSON with service, category, priority, reason, requirements, and summary.
  - Malformed JSON or API errors never crash the app or write unchecked data.

### Phase 4: Email Integration and Complete Workflow Automation
- **Dependencies:** Phase 3.
- **Scope:** Personalised email generator (no unguaranteed price/date promises); Python `smtplib` + `draft` mode; end-to-end 8-stage workflow orchestrator triggered by a single `POST /api/leads` call.
- **Acceptance Criteria:**
  - Single `POST /api/leads` call executes validation -> duplicate check -> DB save -> AI analysis -> DB update -> email generation -> send/draft -> final `email_status` update.
  - Outcome of every stage is traceable in DB and logs.

### Phase 5: Error Handling and Reliability
- **Dependencies:** Phase 4.
- **Scope:** Explicit handling and automated Pytest coverage (with mocks for external failures) for all 7 Module 6 scenarios: invalid input, missing fields, LLM/API failure, invalid AI JSON, DB failure, email delivery failure, duplicate submissions.
- **Acceptance Criteria:**
  - Every Module 6 scenario has a passing automated test and clear fallback behaviour.

### Phase 6: Frontend and Optional Features
- **Dependencies:** Phase 5.
- **Scope:** React + Vite UI with customer enquiry form and Lead Management Dashboard; selected optional features (Lead Dashboard, Follow-up Reminders, Controlled Retry endpoint, Human Approval Workflow for drafts, Structured Logging).
- **Acceptance Criteria:**
  - Users can submit enquiries from the browser UI and view leads/statuses in the dashboard.
  - Optional features work cleanly without breaking mandatory flow.

### Phase 7: Testing, Security Audit and Bug Fixing
- **Dependencies:** Phase 6.
- **Scope:** Run at least 10 varied test enquiries (clear, vague, short, off-topic, duplicate, invalid); verify clean-setup run; audit `.gitignore`, `.env.example`, and git history for secrets; fix any discovered bugs.
- **Acceptance Criteria:**
  - All automated tests pass.
  - 10+ varied enquiries tested with documented results.
  - Zero secrets in repository or commit history.

### Phase 8: Documentation and Final Submission
- **Dependencies:** Phase 7.
- **Scope:** Finalise `README.md` (setup, config, assumptions, mocks, error handling, challenges & solutions), verify diagrams match implementation, capture `screenshots/`, record 3–5 minute demonstration video, complete Final Submission Checklist.
- **Acceptance Criteria:**
  - All 10 deliverables and all checklist items in `Junior_AI_Automation_Assignment.pdf` are complete.
