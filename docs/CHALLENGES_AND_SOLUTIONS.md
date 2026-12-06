# Challenges and Solutions — LeadFlow AI

This document records the genuine engineering, environment, reliability, and architectural challenges encountered while building **LeadFlow AI** across Phases 1–8, along with the implemented solutions, rationale, and trade-offs.

---

## 1. Windows Application Control Blocking Compiled Python Extensions (`SQLAlchemy`)

- **Problem:** Installing newer `SQLAlchemy` builds (`2.1.10`) failed at runtime on Windows because Windows Application Control (Smart App Control) blocked the compiled Cython extension `_collections_cy.pyd`.
- **Solution:** Pinned pure-Python `sqlalchemy==2.0.44` (`py3-none-any.whl`) in `requirements.txt` and avoided binary extensions where pure-Python wheels exist.
- **Why Chosen:** Ensures zero-friction installation and execution on locked-down Windows developer machines without weakening OS security policies.
- **Trade-off:** Slightly slower micro-benchmarks than Cython-accelerated SQLAlchemy, which is negligible for a local SQLite assessment workload.

---

## 2. Windows Application Control Blocking Native Rollup Binaries in Vite

- **Problem:** Running `npm run build` in `frontend/` failed when Vite attempted to load the native `@rollup/rollup-win32-x64-msvc` binary under Windows Application Control.
- **Solution:** Added `"overrides": { "rollup": "npm:@rollup/wasm-node@^4.40.0" }` in `frontend/package.json` so Vite uses the WebAssembly Rollup build instead of the native `.node` binary.
- **Why Chosen:** Keeps standard `vite build` and `vite` dev workflows working reliably on Windows without manual binary signing or disabling OS protections.
- **Trade-off:** WebAssembly bundling is marginally slower (~8.8s production build) than native C++ Rollup, which is completely acceptable for a small React SPA.

---

## 3. Windows Python Path & Microsoft Store Alias Collisions

- **Problem:** Invoking bare `python` in PowerShell triggered the Windows Store alias or resolved to a system interpreter rather than the project virtual environment.
- **Solution:** Standardized all commands, documentation, and verification scripts on explicit `.\.venv\Scripts\python.exe` invocations.
- **Why Chosen:** Eliminates environment drift and ensures Pytest, FastAPI, and secret-check scripts always run against `.venv` dependencies.
- **Trade-off:** Commands are slightly more verbose in documentation, though unambiguous for evaluators on Windows.

---

## 4. Gemini Model Availability Changes (`404 NOT_FOUND` on `gemini-2.5-flash`)

- **Problem:** Early Phase 3 live testing against `gemini-2.5-flash` returned `404 NOT_FOUND` because that model identifier was unavailable to new Gemini API accounts.
- **Solution:** Made `GEMINI_MODEL` environment-driven in `backend/app/core/config.py` and switched the default to `gemini-3.5-flash-lite`, which was live-verified across 10 diverse enquiries.
- **Why Chosen:** Decouples model selection from application code so future model deprecations require only a `.env` change.
- **Trade-off:** Newer lite models may have slightly different verbosity characteristics, mitigated by strict Pydantic output validation.

---

## 5. Enforcing Strict Structured JSON & Prompt-Injection Resistance from LLMs

- **Problem:** LLM outputs can drift from expected JSON schemas, include extra keys, wrap responses in Markdown, or follow untrusted instructions embedded inside a customer's enquiry text.
- **Solution:**
  - Enabled `response_mime_type="application/json"` in `google-genai` calls.
  - Validated every AI response through strict Pydantic models (`AIAnalysis`, `GeneratedEmail`) configured with `extra="forbid"`.
  - Wrapped untrusted customer text inside explicit XML-style boundaries in `backend/app/prompts/lead_analysis.txt` and `email_generation.txt`.
  - Routed any `JSONDecodeError` or `ValidationError` to `processing_status = "MANUAL_REVIEW"` so unvalidated output is never persisted.
- **Why Chosen:** Guarantees database integrity and prevents malformed AI output from breaking downstream email generation or UI rendering.
- **Trade-off:** Strict schema rejection increases `MANUAL_REVIEW` fallbacks if the LLM returns unexpected fields, prioritizing correctness over permissive parsing.

---

## 6. Preventing Silent Lead Loss During External API or Database Failures

- **Problem:** If a monolithic request runs AI analysis before saving the lead, a Gemini timeout or rate limit loses the customer's enquiry completely.
- **Solution:** Split persistence into short SQLite transactions in `workflow_service.py`:
  1. Commit the validated lead (`PENDING`) *before* calling Gemini.
  2. Commit AI results (`ANALYSED`) or fallback (`MANUAL_REVIEW`) *before* email delivery.
  3. Return HTTP `503 Service Unavailable` with explicit rollback if SQLite itself fails.
- **Why Chosen:** Guarantees 100% enquiry durability even when external APIs fail or time out.
- **Trade-off:** Requires multi-step status tracking (`PENDING`, `ANALYZING`, `ANALYSED`, `MANUAL_REVIEW`) and an `/api/admin/leads/interrupted` recovery view.

---

## 7. Preventing Duplicate Email Sends Under Retries or Concurrent Operator Clicks

- **Problem:** If an operator clicks "Approve & Send" twice or an automated retry runs while an SMTP call is in flight, a customer could receive duplicate emails—or an uncertain network failure could leave delivery state ambiguous.
- **Solution:**
  - Implemented `mark_email_sending()` in `lead_service.py` using an atomic conditional SQL `UPDATE ... WHERE id = :id AND email_status IN (...)`, returning `False` if another worker already claimed `SENDING`.
  - Blocked automatic or manual retries whenever `email_status == "SENDING"`.
  - Recorded every delivery outcome in the `email_attempts` audit table.
- **Why Chosen:** Prevents race conditions without needing an external Redis lock or message broker.
- **Trade-off:** A process crash mid-SMTP-socket requires manual inspection via `/admin/system` (Interrupted Leads) before re-sending, which is safer than risking duplicate customer emails.

---

## 8. Separating Public Customer Website from Protected Employee Dashboard

- **Problem:** Initially, the customer enquiry form lived inside the same dashboard view as internal AI scores, priority reasons, and email drafts—exposing internal sales intelligence to public visitors.
- **Solution:** Refactored the system in Phase 6B into:
  - `PublicLayout` (`/`, `/services`, `/contact`) calling `POST /api/leads`, which returns only `PublicLeadAckResponse` (`id`, `status: "received"`, `message`, `created_at`).
  - `AdminLayout` (`/admin/login`, `/admin`, `/admin/leads`, `/admin/emails`, `/admin/follow-ups`, `/admin/system`) calling `/api/admin/*` protected by `X-Admin-Token` (`hmac.compare_digest` in `backend/app/core/security.py`).
- **Why Chosen:** Aligns with real-world security boundaries and prevents leaking internal lead scoring or prompts to customers.
- **Trade-off:** Adds an extra login step (`ADMIN_TOKEN`) for operators during local demos.

---

## 9. Safe Email Automation Testing Without Live SMTP Credentials

- **Problem:** Sending real emails during automated tests or local development risks spamming external addresses and fails when no SMTP server credentials are available.
- **Solution:** Implemented dual `EMAIL_MODE` (`draft` default vs `smtp` in `email_service.py`), paired with comprehensive Pytest mocks for SMTP `STARTTLS`, `SMTPAuthenticationError`, `SMTPException`, and `OSError` timeout paths.
- **Why Chosen:** Enables full live verification of Gemini email generation (`draft` mode) while thoroughly testing SMTP error/retry handling safely.
- **Trade-off:** Live SMTP delivery against an external mail provider remains unverified until real SMTP credentials are supplied in `.env`.

---

## 10. Local Development Port Conflicts (`8000`, `8010`, `5173`)

- **Problem:** Default ports (`8000`, `8010`, `5173`) can be occupied by unrelated services on Windows developer machines.
- **Solution:** Configured `VITE_API_BASE_URL` in `frontend/.env` and `CORS_ORIGINS` in backend `.env` so both servers can run cleanly on alternative ports (e.g., `8011` and `5174`) without modifying source code.
- **Why Chosen:** Makes local evaluation resilient across different evaluator environments.
- **Trade-off:** Evaluators must keep `VITE_API_BASE_URL` and `CORS_ORIGINS` aligned if they change default ports.

---

## 11. Reliable Duplicate Protection Without External Cache

- **Problem:** Double-clicking submit or re-submitting identical enquiries could create duplicate leads and trigger redundant Gemini API calls and duplicate emails.
- **Solution:** Computed a deterministic SHA-256 `duplicate_fingerprint` from normalized `email|service_required|enquiry_description`, enforced by a database `UNIQUE` constraint and pre-insert lookup returning HTTP `409 Conflict` before AI or email stages run.
- **Why Chosen:** Works reliably across server restarts using SQLite alone, with zero extra infrastructure.
- **Trade-off:** Exact-match normalization rejects identical re-submissions indefinitely rather than only within a rolling time window; changing the email, service, or description allows a new enquiry.
