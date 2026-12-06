# Independent Source-Code Audit Fixes — LeadFlow AI

This document records the corrections made in response to an independent source-code audit of `LeadFlow-AI`, along with affected files and verified test evidence.

---

## Summary of Fixes

### 1. SMTP Uncertainty Handling (`SMTPServerDisconnected`, Post-Submit Timeouts & Network Errors)
- **Finding:** Post-submission SMTP timeouts and disconnections could leave delivery in an ambiguous state, yet the workflow previously marked them `FAILED`, allowing future automatic/manual retries or approval resending. `SMTPServerDisconnected` was also caught only by the generic `SMTPException` handler without distinguishing pre- vs. post-submission.
- **Fix:**
  - Added `uncertain: bool = False` to `EmailDeliveryError` in [email_service.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/services/email_service.py).
  - Caught `smtplib.SMTPServerDisconnected` explicitly *before* `smtplib.SMTPException`: pre-submit disconnects raise `retryable=True, uncertain=False`; post-submit disconnects (`submitted=True`), post-submit `TimeoutError`, and post-submit `OSError` raise `retryable=False, uncertain=True`.
  - Added `mark_email_uncertain()` in [lead_service.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/services/lead_service.py), preserving `email_status = "SENDING"`, storing `email_error`, flagging follow-up, and recording an `EmailAttempt` with `outcome = "UNCERTAIN"`.
  - Updated [workflow_service.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/services/workflow_service.py) (`process_lead_submission`, `approve_lead_email`, `retry_lead_processing`) to call `mark_email_uncertain()` and stop immediately whenever `exc.uncertain` is `True`.
  - Updated `admin_retry_lead` in [admin.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/api/admin.py) to return `409 Conflict` when `email_status == "SENDING"`, matching `admin_approve_email` so automatic retry, manual retry, and approval-based resending are all blocked until manual reconciliation.

### 2. SMTP Retry Concurrency & Atomic Draft Edit Guard
- **Finding:** `process_lead_submission()` called `mark_email_sending()` once before the retry loop; after attempt 1 marked the row `FAILED`, attempt 2 sent without reacquiring the atomic `SENDING` lock. Additionally, `record_human_approval_draft()` did not atomically guard against concurrent `SENDING` or `SENT` transitions.
- **Fix:**
  - Moved `lead = mark_email_sending(db, lead)` inside the `for attempt in range(1, EMAIL_PRE_SUBMIT_MAX_ATTEMPTS + 1):` loop in [workflow_service.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/services/workflow_service.py) so every SMTP attempt atomically reacquires `SENDING`.
  - Updated `record_human_approval_draft()` in [lead_service.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/services/lead_service.py) to execute an atomic conditional SQL `UPDATE` (`WHERE Lead.id == lead.id AND Lead.email_status NOT IN ('SENT', 'SENDING')`), rolling back and raising `EmailDeliveryError` if `rowcount != 1`.

### 3. Follow-Up Timing (`follow_up_due_at` UTC Check & Frontend Distinction)
- **Finding:** `get_admin_stats()` counted every lead with `follow_up_needed=True` as `follow_ups_due` without checking `follow_up_due_at`.
- **Fix:**
  - Updated `get_admin_stats()` in [lead_service.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/services/lead_service.py) to compare `Lead.follow_up_due_at` against `datetime.now(timezone.utc).replace(tzinfo=None)` (matching SQLite's naive UTC timestamps): `follow_ups_due` counts overdue/immediate reminders (`follow_up_due_at IS NULL OR follow_up_due_at <= now_utc`), and `follow_ups_upcoming` counts future reminders (`follow_up_due_at > now_utc`).
  - Added `follow_ups_upcoming: int = 0` to `AdminStatsResponse` in [lead.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/schemas/lead.py).
  - Updated [AdminOverviewPage.jsx](file:///c:/Users/yasha/Downloads/LeadFlow-AI/frontend/src/pages/admin/AdminOverviewPage.jsx) to display upcoming count alongside `Follow-Ups Due`, and [AdminFollowUpsPage.jsx](file:///c:/Users/yasha/Downloads/LeadFlow-AI/frontend/src/pages/admin/AdminFollowUpsPage.jsx) to display explicit **Overdue** vs **Upcoming** status badges.

### 4. Unused `DUPLICATE_WINDOW_HOURS` Configuration
- **Finding:** `DUPLICATE_WINDOW_HOURS=24` existed in `.env.example` even though duplicate protection uses a permanent SHA-256 `duplicate_fingerprint` (`UNIQUE` index on `email|service_required|enquiry_description`).
- **Fix:** Removed `DUPLICATE_WINDOW_HOURS=24` from [.env.example](file:///c:/Users/yasha/Downloads/LeadFlow-AI/.env.example) and documented the permanent SHA-256 unique fingerprint rule directly.

### 5. Secret Scanner Fallback Without Git Metadata
- **Finding:** `scripts/check_secrets.py` swallowed `git ls-files` errors and fell back to scanning only `.env.example`.
- **Fix:** Updated [check_secrets.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/scripts/check_secrets.py) to print a clear notice and recursively scan non-ignored workspace files on disk whenever `git ls-files` fails or Git metadata is unavailable (and fail if zero files are found).

### 6. Additional Hardening
- **SQLite Foreign Keys:** Added a SQLAlchemy `connect` event listener in [database.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/core/database.py) executing `PRAGMA foreign_keys=ON` for SQLite connections.
- **Certificate-Verifying SMTP TLS:** Passed `ssl.create_default_context()` to `smtplib.SMTP_SSL(..., context=ssl_context)` and `server.starttls(context=ssl_context)` in [email_service.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/services/email_service.py).
- **Sanitized Public `422` Validation Responses:** Stripped raw `"input"` and `"ctx"` values from `validation_exception_handler` in [main.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/backend/app/main.py) so `422` responses report field locations (`loc`) and messages (`msg`) without echoing raw submitted input.

---

## Verification Evidence

- **Regression Tests Added:** [test_independent_audit_fixes.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/tests/test_independent_audit_fixes.py) (`7` new focused tests) and updated `test_admin_stats_reflect_all_database_records` in [test_phase6b_security_and_admin.py](file:///c:/Users/yasha/Downloads/LeadFlow-AI/tests/test_phase6b_security_and_admin.py).
- **Backend Test Suite (`.\.venv\Scripts\python.exe -m pytest -q`):** `101 passed in 25.59s` (`0` failed, `0` skipped, `0` warnings).
- **Frontend Production Build (`npm run build` in `frontend/`):** `✓ built in 11.67s` (`dist/index.html`, `dist/assets/index-BvC9jLs5.css`, `dist/assets/index-CN2mCrBc.js`).
- **Secret Scanner (`.\.venv\Scripts\python.exe scripts/check_secrets.py`):** `Security check passed: scanned 88 file(s), 0 secret patterns found.`
