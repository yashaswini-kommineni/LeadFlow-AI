# Reliability Design — LeadFlow AI

This document details LeadFlow AI's error-handling, bounded retry, logging, interrupted-workflow recovery, and security hardening architecture (Phase 5).

---

## 1. Mandatory Module 6 Error Scenarios

| Scenario | System Behaviour | Caller Sees | Database / Log Record |
| :--- | :--- | :--- | :--- |
| **1. Invalid input** | Rejected at Pydantic boundary (`LeadCreate`). | `HTTP 422` with field-level details. | 0 DB rows, 0 AI/email calls; `stage=validation event=input_rejected` logged. |
| **2. Missing customer info** | Missing/empty/whitespace fields rejected. | `HTTP 422` naming exact missing fields. | 0 DB rows, 0 AI/email calls. |
| **3. LLM or API failure** | Bounded retries for transient errors; permanent errors skip retries. | `HTTP 201` with `MANUAL_REVIEW` + safe acknowledgement draft/email. | Original lead preserved, AI fields `NULL`, `processing_error` + `retry_count` saved. |
| **4. Invalid AI JSON** | `validate_ai_json()` rejects malformed/extra/invalid schema (`retryable=False`). | `HTTP 201` with `MANUAL_REVIEW`. | Unvalidated output discarded; AI fields stay `NULL`. |
| **5. Database failure** | `db.rollback()` on any `SQLAlchemyError`. | `HTTP 503` advising retry (never false `200`/`201`). | Transaction rolled back; `event=database_failure*` logged. |
| **6. Email delivery failure** | Pre-submit transient failure retried at most once; permanent/post-submit errors not retried. | `HTTP 201` with `email_status=FAILED` or `HTTP 503` if post-SMTP DB commit fails. | Lead & AI analysis preserved; `EmailAttempt` recorded. |
| **7. Duplicate submission** | SHA-256 `duplicate_fingerprint` + DB `UNIQUE` constraint. | `HTTP 409 Conflict`. | No duplicate DB row, 0 AI/email calls; `event=duplicate_detected` logged. |

---

## 2. Controlled Gemini Retry Policy

- **Settings:** `AI_MAX_ATTEMPTS=3`, `AI_RETRY_BASE_DELAY_SECONDS=1`, `AI_RETRY_MAX_DELAY_SECONDS=4`, `GEMINI_TIMEOUT_SECONDS=20`.
- **SDK retries disabled:** `HttpRetryOptions(attempts=1)` prevents nested retry multiplication.
- **Exponential backoff:** `delay = min(base_delay * (2 ** (attempt - 1)), max_delay)` -> `1s`, `2s` (total backoff wait <= `3s` for 3 attempts).
- **Maximum configured workflow AI wait:** `3 attempts * 20s timeout + 3s backoff = 63s` worst case.
- **Retried (transient):** HTTP `429` rate limit, `500`/`502`/`503` unavailable, `408`/`504`/socket timeouts, `ConnectionError`/`OSError`.
- **Not retried (permanent):** Missing API key, `401`/`403` auth errors, `400`/`404` invalid model, safety-blocked responses, malformed JSON, schema validation errors.
- **`retry_count` meaning:** Number of AI retries performed for that lead (`0` on first-attempt success or permanent error).

---

## 3. Safe Email Retry & Delivery Uncertainty

- **Definitely failed before submission (`retryable=True`):** `SMTPConnectError` or pre-login `TimeoutError`/`OSError` before `server.send_message(msg)` -> retried at most once (`EMAIL_PRE_SUBMIT_MAX_ATTEMPTS=2`), recording every attempt in `email_attempts`.
- **Permanent failure (`retryable=False`):** `SMTPAuthenticationError`, `SMTPRecipientsRefused`, `SMTPException`, missing config, header injection -> never retried.
- **Uncertain delivery outcome (`retryable=False`):** Timeout/disconnect *after* `server.send_message(msg)` begins, OR DB failure *after* SMTP accepts -> never auto-retried to avoid duplicate customer emails; lead remains in `FAILED` or `SENDING` for manual reconciliation.
- **SMTP acceptance vs inbox delivery:** Ordinary SMTP `250 OK` means the relay accepted the message, not guaranteed inbox placement (no exactly-once guarantee).

---

## 4. Logging & Troubleshooting

- Implemented via Python's standard `logging` (`leadflow.*` namespace) in `backend/app/core/logging_config.py`.
- Console logging always active; optional bounded `RotatingFileHandler` (`logs/leadflow.log`, `1 MB` x `3` backups) controlled by `LOG_TO_FILE` (`logs/` is excluded by `.gitignore`).
- **Sensitive data excluded:** API keys, SMTP passwords, auth headers, full customer emails, full enquiry texts, full email bodies, and raw provider exceptions are never logged.
- **Troubleshooting a lead:** Filter logs by `lead_id=<ID>` to trace `persistence -> ai_analysis -> email_generation -> email_delivery -> workflow`.

---

## 5. Interrupted Workflow Recovery

- If the server crashes between commits, leads may remain in `PENDING`, `ANALYZING`, or `SENDING`.
- `GET /api/leads/interrupted?stale_after_minutes=10` (local development only) lists stale records in those states for manual inspection without blindly resending potentially delivered emails.

---

## 6. Security Safeguards

- `scripts/check_secrets.py` scans Git-tracked files and `.env.example` for accidental credential patterns (`AIza...`, `AQ....`, `sk-...`, `ghp_...`, private keys) without printing secret values.
- Real credentials belong **only** in `.env` (ignored by `.gitignore`).
