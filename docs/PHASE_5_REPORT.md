# Phase 5 Learning & Handover Report

**Phase:** Phase 5 — Reliability Audit, Bounded Retries, Structured Logging, Recovery & Security Hardening
**Project:** LeadFlow AI — AI-Powered Business Lead Management & Automated Follow-up System

---

## 1–12. Core Reliability & Security Concepts Explained Simply

1. **Exception Handling:** Catching specific error classes (`APIError`, `SMTPException`, `SQLAlchemyError`, `ValidationError`) at module boundaries so failures degrade gracefully instead of crashing the server or leaking stack traces.
2. **Transient vs Permanent Failures:** *Transient* failures (HTTP `429` rate limit, `503` unavailable, temporary network/connect timeout) may succeed on a retry. *Permanent* failures (`401`/`403` bad credentials, `404` invalid model, malformed JSON, `SMTPRecipientsRefused`) will fail every time and must **not** be retried.
3. **Exponential Backoff:** Waiting progressively longer between retries (`1s -> 2s`, capped at `AI_RETRY_MAX_DELAY_SECONDS=4s`) so we don't overwhelm a struggling external API.
4. **Bounded Retries:** Capping attempts (`AI_MAX_ATTEMPTS=3`) and disabling SDK-level hidden retries (`HttpRetryOptions(attempts=1)`) so total wait time stays predictable (max `63s` worst case) and requests never hang indefinitely.
5. **Database Rollback:** Calling `db.rollback()` whenever a commit/query fails so partial or corrupt changes are undone cleanly.
6. **Race Conditions:** Two identical requests arriving simultaneously could both pass an application `SELECT` check; our database-level `UNIQUE` constraint on `duplicate_fingerprint` prevents duplicate rows even under concurrency.
7. **Idempotency & Duplicate Protection:** Submitting the same enquiry twice produces `409 Conflict` without creating a second DB row or triggering duplicate AI/email calls.
8. **SMTP Delivery Uncertainty:** If a connection drops *after* `server.send_message(msg)` begins—or DB commit fails *after* SMTP accepts—we cannot know for sure whether the recipient received the email. We mark it `uncertain` / `SENDING` and **never** auto-retry blindly.
9. **Logging Levels:** `INFO` for normal milestones (`lead_created`, `completed`, `draft_saved`), `WARNING` for recoverable issues (`retry_scheduled`, `input_rejected`, `manual_review_required`), and `ERROR` for DB failures or exhausted retries.
10. **Audit Trails:** Combining `leads` status fields, `email_attempts` rows, and `lead_id`-tagged logs gives a complete timeline for every lead.
11. **Interrupted Workflow States:** If the process crashes mid-flight, leads can be left in `PENDING`, `ANALYZING`, or `SENDING`. `GET /api/leads/interrupted?stale_after_minutes=10` surfaces them safely for manual review.
12. **Sensitive Data Protection:** Logs never record API keys, SMTP passwords, auth headers, full customer emails, full enquiry texts, or full email bodies. `scripts/check_secrets.py` scans tracked files before commits.

---

## 13. Important Code Changes in Execution Order

1. **`backend/app/core/logging_config.py`**: Configures `leadflow.*` console logging and optional `logs/leadflow.log` (`RotatingFileHandler`, 1 MB x 3).
2. **`backend/app/main.py`**: Initializes logging in `lifespan` and logs `RequestValidationError` field names (`422`) without raw input values.
3. **`backend/app/services/ai_service.py`**: Classifies errors with `retryable=True/False` and adds `run_ai_with_retries()` with injectable `sleep_fn`.
4. **`backend/app/services/email_service.py`**: Tracks `submitted` flag around `server.send_message(msg)` so only pre-submit `SMTPConnectError` / pre-submit `TimeoutError`/`OSError` are marked `retryable=True`.
5. **`backend/app/services/workflow_service.py`**: Uses `run_ai_with_retries()`, persists `retry_count`, and allows at most 1 pre-submit SMTP retry.
6. **`backend/app/services/lead_service.py` & `api/leads.py`**: Adds `find_interrupted_leads()` and `GET /api/leads/interrupted`.
7. **`scripts/check_secrets.py`**: Local secret-pattern scanner for tracked files and `.env.example`.

---

## 14. Technical Interview Questions & Answers (15)

1. **Why disable `google-genai` SDK retries when you built your own retry loop?** To avoid nested retry multiplication (e.g., 3 app retries x 3 SDK retries = 9 calls) and keep `retry_count` accurate.
2. **Which AI errors do you retry and which do you skip?** Retry `429`, `500`/`502`/`503`, `408`/`504`, and network/socket timeouts; skip `401`/`403`, `400`/`404`, missing key, safety blocks, and invalid JSON.
3. **Why inject `sleep_fn` into `workflow_service`?** So unit tests can verify exact exponential backoff delays (`[1.0, 2.0]`) instantly without waiting real seconds.
4. **What is the maximum AI wait time with default settings?** `3 attempts * 20s timeout + (1s + 2s) backoff = 63 seconds`.
5. **Why is `retry_count` stored on `Lead`?** Evaluators and operators can see how many AI retries were needed, or if retries were exhausted.
6. **Why never retry an SMTP timeout that happens after `send_message()` starts?** The server may have already queued the email; retrying could send a duplicate email to the customer.
7. **How do you distinguish pre-submit vs post-submit SMTP errors?** A local `submitted` boolean is set to `True` immediately before `server.send_message(msg)`.
8. **Why not log the full customer enquiry or email body?** They contain customer PII and could bloat logs or violate privacy expectations.
9. **How do you troubleshoot a specific lead in production?** Search logs for `lead_id=<id>` and inspect `GET /api/leads/{id}` + `GET /api/leads/{id}/email-attempts`.
10. **What does `GET /api/leads/interrupted` do?** Finds leads stuck in `PENDING`, `ANALYZING`, or `SENDING` whose `updated_at` is older than `stale_after_minutes`.
11. **Why doesn't `GET /api/leads/interrupted` auto-resend `SENDING` leads?** Because `SENDING` means an SMTP call may have already succeeded before a crash or DB failure.
12. **How did you prevent real API keys from being committed in `.env.example`?** Restored `.env.example` to placeholders, verified `git log -p --all` has 0 secret matches, and added `scripts/check_secrets.py`.
13. **What is the difference between `422`, `409`, and `503` in this API?** `422` = invalid input; `409` = duplicate lead; `503` = database failure / uncertain post-SMTP commit.
14. **Why use `RotatingFileHandler` when `LOG_TO_FILE=true`?** Prevents log files from growing unbounded and filling disk space.
15. **What optional features from the assignment are now implemented vs still pending?** Controlled retry mechanisms and logging/monitoring are implemented for the backend; Lead Dashboard UI, Follow-up Reminders, and Human Approval Workflow remain for Phase 6.
