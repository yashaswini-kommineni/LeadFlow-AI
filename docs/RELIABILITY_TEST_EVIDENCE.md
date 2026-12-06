# Reliability Test Evidence (Module 6 & Phase 5)

**Test Run:** `.\.venv\Scripts\python.exe -m pytest -v`
**Note:** All automated reliability tests use isolated temporary SQLite databases and mocked/simulated external failures. Live Gemini (`10/10`) and live draft mode (`3/3`) were verified in Phases 3 and 4.

---

## Consolidated Module 6 Verification Matrix

| Scenario | Requirement | Simulated Failure / Input | Expected & Actual Behaviour | Test Name | HTTP | DB State | AI / Email Calls |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| **1. Invalid input** | M6-S1 | Bad email, unsupported service, >5000 chars | Rejected before DB/AI/email | `test_invalid_email_rejected_without_db_write` (+3 more) | `422` | 0 rows | 0 AI, 0 email |
| **2. Missing customer info** | M6-S2 | Missing `customer_name`, missing `email`, whitespace `company_name`/`enquiry` | Exact missing field in `loc` | `test_missing_customer_name_rejected_without_db_write` (+3 more) | `422` | 0 rows | 0 AI, 0 email |
| **3. LLM / API failure** | M6-S3 | Missing key, `401`, `403`, `404`, `429`, `503`, `TimeoutError`, blocked | Retries transient (`429`/`503`/timeout), skips permanent (`401`); fallback `MANUAL_REVIEW` | `test_transient_ai_failure_retries_with_backoff_and_succeeds`, `test_ai_retry_exhaustion_caps_delay_and_falls_back_to_manual_review`, `test_permanent_ai_failure_does_not_retry` | `201` | Lead saved, AI fields `NULL`, `MANUAL_REVIEW` | Safe fallback draft |
| **4. Invalid AI JSON** | M6-S4 | Empty, malformed JSON, missing field, bad enum, wrong type, extra key | Rejected by `validate_ai_json()`; never stored | `test_invalid_ai_json_rejected_by_validator` (9 cases) | `201` | AI fields `NULL`, `MANUAL_REVIEW` | 0 retries |
| **5. Database failure** | M6-S5 | `OperationalError` on insert, post-AI update, pre-SMTP, post-SMTP | Rolled back, no false `200`/`201` | `test_database_failure_returns_503_and_rolls_back`, `test_db_update_failure_after_ai_preserves_original_lead`, `test_db_failure_before_sending_prevents_smtp_call`, `test_db_failure_after_smtp_acceptance_reports_uncertain_outcome` | `503` | Preserved / rolled back | Pre-SMTP stops SMTP |
| **6. Email delivery failure** | M6-S6 | Missing SMTP config, `SMTPAuthenticationError`, `SMTPConnectError`, `TimeoutError` (pre & post-submit), `SMTPRecipientsRefused` | Pre-submit `SMTPConnectError` retried once; auth/refusal/post-submit not retried; AI & lead intact | `test_safe_smtp_pre_submit_retry_succeeds_and_records_attempts`, `test_uncertain_post_submit_smtp_timeout_is_not_retried`, `test_email_failure_preserves_lead_and_ai_analysis` | `201` | Lead & AI intact, `EmailAttempt` logged | Pre-submit retried; post-submit not retried |
| **7. Duplicate submission** | M6-S7 | Exact duplicate, whitespace/case variation, concurrent DB `UNIQUE` constraint | Rejected; different enquiries from same customer accepted | `test_duplicate_submission_returns_409`, `test_duplicate_prevention_enforced_by_database_constraint`, `test_invalid_and_duplicate_submissions_skip_ai_and_email` | `409` | 1 row only | 0 AI, 0 email |

---

## Additional Phase 5 Evidence

- **Sanitized Logging (`test_logging_records_events_without_sensitive_data`):** Verified `event=lead_created`, `stage=ai_analysis event=started`, `event=completed`, `event=draft_saved` appear in `leadflow` logs while customer email, enquiry text, fake `GEMINI_API_KEY`, and `SMTP_PASSWORD` are absent.
- **Interrupted Lead Recovery (`test_interrupted_leads_endpoint_identifies_stale_records_only`):** Verified `GET /api/leads/interrupted?stale_after_minutes=10` returns only stale `ANALYZING` / `SENDING` leads.
- **Secret Check (`scripts/check_secrets.py`):** Verified `0 secret patterns found` across all tracked files + `.env.example`, and unit-tested detection on a synthetic `AIza...` file.
