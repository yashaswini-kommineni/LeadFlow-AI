# Phase 2 Learning & Handover Report

**Phase:** Phase 2 — Lead Capture, Input Validation, SQLite Database Integration & Duplicate Protection
**Project:** LeadFlow AI — AI-Powered Business Lead Management & Automated Follow-up System

---

## 1. Implementation Summary

Phase 2 built the complete lead capture and persistence layer on top of Phase 1 without disturbing existing health checks:
- Installed `sqlalchemy==2.0.44`, `email-validator==2.4.0`, and `python-dotenv==1.2.4` in `.venv` and pinned them in `requirements.txt`.
- Centralized service categories (`ServiceCategory`) and workflow/email statuses (`ProcessingStatus`, `EmailStatus`) in `backend/app/core/constants.py`.
- Implemented environment-driven SQLite + SQLAlchemy 2.0 configuration, session lifecycle (`get_db`), and startup table creation (`init_db` via FastAPI `lifespan`) in `backend/app/core/database.py`.
- Created the `Lead` ORM model (`backend/app/models/lead.py`) with all mandatory fields, nullable AI fields (kept `NULL` until Phase 3), audit timestamps, error tracking, and a `UNIQUE` `duplicate_fingerprint` column.
- Implemented strict Pydantic input validation (`LeadCreate`) and safe response schemas (`LeadResponse`, `LeadListResponse`) in `backend/app/schemas/lead.py`.
- Implemented deterministic SHA-256 duplicate detection, transaction rollback, and `IntegrityError` discrimination in `backend/app/services/lead_service.py`.
- Exposed `POST /api/leads`, `GET /api/leads`, and `GET /api/leads/{lead_id}` in `backend/app/api/leads.py`.
- Verified all 18 automated Pytest cases (3 Phase 1 + 15 Phase 2) and ran live HTTP verification on port `8010`.

---

## 2. Files Created or Modified

| File | Action |
| :--- | :--- |
| `requirements.txt` | Modified (added Phase 2 direct dependencies) |
| `backend/app/core/__init__.py` | Created |
| `backend/app/core/config.py` | Created |
| `backend/app/core/constants.py` | Created |
| `backend/app/core/database.py` | Created |
| `backend/app/models/__init__.py` | Created |
| `backend/app/models/lead.py` | Created |
| `backend/app/schemas/__init__.py` | Created |
| `backend/app/schemas/lead.py` | Created |
| `backend/app/services/__init__.py` | Created |
| `backend/app/services/lead_service.py` | Created |
| `backend/app/api/__init__.py` | Created |
| `backend/app/api/leads.py` | Created |
| `backend/app/main.py` | Modified (added `lifespan` DB init and `leads_router`) |
| `tests/test_leads.py` | Created (15 isolated Phase 2 tests) |
| `README.md` | Modified |
| `docs/ARCHITECTURE.md` | Modified |
| `docs/REQUIREMENTS_TRACKER.md` | Modified |
| `docs/PHASE_2_REPORT.md` | Created |

---

## 3. Purpose of Each File

- **`backend/app/core/config.py`**: Loads `.env` using `python-dotenv` and exposes `Settings` (`app_name`, `app_env`, `database_url`).
- **`backend/app/core/constants.py`**: Single source of truth for `ServiceCategory` (6 values), `ProcessingStatus`, and `EmailStatus`.
- **`backend/app/core/database.py`**: Configures the SQLAlchemy `engine`, `SessionLocal`, `Base` (`DeclarativeBase`), `init_db()`, and `get_db()` dependency with rollback and `close()`.
- **`backend/app/models/lead.py`**: Defines the `leads` SQLite table with primary key, types, constraints, defaults, and timestamps.
- **`backend/app/schemas/lead.py`**: Defines `LeadCreate` (input validation) and `LeadResponse` / `LeadListResponse` (safe output serialization hiding `duplicate_fingerprint`).
- **`backend/app/services/lead_service.py`**: Implements `normalize_text()`, `generate_duplicate_fingerprint()`, `create_lead()`, `get_leads()`, `get_lead_by_id()`, and custom `DuplicateLeadError` / `DatabaseOperationError`.
- **`backend/app/api/leads.py`**: FastAPI `APIRouter` mapping HTTP endpoints to service calls and converting domain exceptions into `409` / `404` / `503`.
- **`backend/app/main.py`**: Wires `lifespan` (`init_db()`), `leads_router`, and preserves `GET /`, `GET /health`, and `/docs`.
- **`tests/test_leads.py`**: Automated Pytest suite using an isolated temporary SQLite database per test (`tmp_path`).

---

## 4. Important Code Explained in Execution Order

1. **Startup (`backend/app/main.py` -> `lifespan`)**: When FastAPI starts, `lifespan` runs `init_db()`, which imports `Lead` and calls `Base.metadata.create_all(bind=engine)` to create the `leads` table if it does not exist yet.
2. **Incoming Request (`POST /api/leads` -> `LeadCreate`)**: Before `submit_lead()` even runs, FastAPI passes the JSON body into `LeadCreate`. Pydantic checks types, required fields, `EmailStr` format, `ServiceCategory` enum membership, length limits, and non-whitespace rules. For `enquiry_description`, the validator checks `value.strip()` is non-empty and returns `value` **unchanged** so original formatting is preserved.
3. **Session Injection (`get_db`)**: FastAPI calls `get_db()`, opening a fresh `SessionLocal()` for that request, yielding it to `submit_lead()`, and closing it in `finally`.
4. **Fingerprint & Duplicate Check (`create_lead`)**: `generate_duplicate_fingerprint()` normalizes `email`, `customer_name`, `company_name`, `service_required`, and `enquiry_description` (collapsing whitespace + lowercasing), serializes them as a JSON array, and computes a 64-char SHA-256 hex digest. `create_lead()` checks if that digest exists; if so, it raises `DuplicateLeadError` -> HTTP `409`.
5. **Insert & Commit (`create_lead`)**: Builds a `Lead` ORM object with `processing_status="PENDING"`, `email_status="PENDING"`, `retry_count=0`, and AI fields left `None`. Calls `db.add(lead)` and `db.commit()`. If a race condition causes an `IntegrityError` on `duplicate_fingerprint`, it rolls back and raises `DuplicateLeadError` (`409`). Any other `SQLAlchemyError` rolls back and raises `DatabaseOperationError` (`503`).
6. **Response (`LeadResponse.model_validate(lead)`)**: Converts the committed `Lead` ORM object into the public JSON schema, intentionally omitting `duplicate_fingerprint`.

---

## 5. Core Concepts Explained Simply

- **Pydantic**: A Python library that validates incoming JSON against type hints (e.g., `EmailStr`, `max_length=100`) and automatically generates clear `422` error messages and Swagger schemas.
- **SQLite**: A lightweight, file-based relational database (`leadflow.db`) built into Python—no separate database server required.
- **ORM (Object-Relational Mapping) & SQLAlchemy**: Lets us define database tables as Python classes (`class Lead(Base)`) and interact with rows as Python objects instead of writing raw SQL strings everywhere.
- **Database Session**: A temporary workspace (`SessionLocal`) for one unit of work. Changes are staged in the session and only saved permanently when `db.commit()` succeeds; if anything fails, `db.rollback()` undoes partial changes.
- **Primary Key (`id`)**: A unique integer identifier for each row in `leads`, auto-incremented by SQLite.
- **Unique Constraint (`duplicate_fingerprint`)**: A database-level rule guaranteeing two rows can never share the same fingerprint, even if two requests arrive at the exact same millisecond.
- **SHA-256**: A deterministic cryptographic hash function that turns any text into a fixed 64-character hexadecimal fingerprint; identical inputs always produce the exact same hash.

---

## 6. How a `POST /api/leads` Request Moves Through the System

`Client JSON` -> `FastAPI Router (api/leads.py)` -> `Pydantic LeadCreate validation` *(if invalid: 422, stop)* -> `get_db() opens SQLite session` -> `create_lead() computes SHA-256 fingerprint` -> `Pre-check query` *(if exists: 409, stop)* -> `db.add(Lead) + db.commit()` *(if DB error: rollback + 503)* -> `LeadResponse JSON (201 Created)` -> `get_db() closes session`.

---

## 7. HTTP Status Codes Used

- **`200 OK`**: Successful `GET /`, `GET /health`, `GET /api/leads`, or `GET /api/leads/{id}`.
- **`201 Created`**: New lead validated, persisted, and committed via `POST /api/leads`.
- **`404 Not Found`**: `GET /api/leads/{id}` requested an ID that does not exist.
- **`409 Conflict`**: Duplicate lead detected by fingerprint or database unique constraint.
- **`422 Unprocessable Entity`**: Missing required field, invalid email, unsupported service, whitespace-only input, or length limit exceeded.
- **`503 Service Unavailable`**: Database connection/commit/query failed; transaction rolled back and caller is advised to retry.

---

## 8. Database Schema (`leads` table)

- `id` (`INTEGER`, PK, autoincrement)
- `customer_name` (`VARCHAR(100)`, NOT NULL)
- `email` (`VARCHAR(254)`, NOT NULL, indexed)
- `company_name` (`VARCHAR(150)`, NOT NULL)
- `service_required` (`VARCHAR(100)`, NOT NULL)
- `enquiry_description` (`TEXT`, NOT NULL)
- `requested_service` (`VARCHAR(100)`, NULL)
- `lead_category` (`VARCHAR(100)`, NULL)
- `priority` (`VARCHAR(20)`, NULL)
- `priority_reason` (`TEXT`, NULL)
- `primary_requirements` (`JSON`, NULL)
- `summary` (`TEXT`, NULL)
- `processing_status` (`VARCHAR(30)`, NOT NULL, default `'PENDING'`)
- `email_status` (`VARCHAR(20)`, NOT NULL, default `'PENDING'`)
- `email_subject` (`VARCHAR(255)`, NULL — planned Phase 4)
- `email_body` (`TEXT`, NULL — planned Phase 4)
- `follow_up_needed` (`BOOLEAN`, NOT NULL, default `False` — planned Phase 6)
- `duplicate_fingerprint` (`VARCHAR(64)`, NOT NULL, UNIQUE, indexed)
- `processing_error` (`TEXT`, NULL)
- `email_error` (`TEXT`, NULL)
- `retry_count` (`INTEGER`, NOT NULL, default `0`)
- `created_at` (`DATETIME`, NOT NULL, UTC)
- `updated_at` (`DATETIME`, NOT NULL, UTC)

---

## 9. Actual Test Results

Command: `.\.venv\Scripts\python.exe -m pytest -v`
- **Passed:** `18` (3 in `tests/test_health.py` + 15 in `tests/test_leads.py`)
- **Failed:** `0`
- **Skipped:** `0`
- **Warnings:** `1` (`StarletteDeprecationWarning: Using 'httpx' with 'starlette.testclient' is deprecated; install 'httpx2' instead.`)
- **Warning Investigation:** This warning originates inside `fastapi/testclient.py` (which imports `starlette.testclient.TestClient`) with `fastapi==0.165.2` + `starlette==1.10.0` + `httpx==0.29.0`. It is an upstream library deprecation notice inside FastAPI/Starlette's test wrapper and **requires no action** in Phase 2.

---

## 10. Actual Live HTTP Request & Response Examples (Fictional Test Data)

Verified against `uvicorn backend.app.main:app --host 127.0.0.1 --port 8010`:

- **Valid Submission (`POST /api/leads` -> `201 Created`):**
  ```json
  {"id":1,"customer_name":"Test User","email":"test.user@example.com","company_name":"Demo Tech Pvt Ltd","service_required":"Web Development","enquiry_description":"Need a corporate website with contact form.","requested_service":null,"lead_category":null,"priority":null,"priority_reason":null,"primary_requirements":null,"summary":null,"processing_status":"PENDING","email_status":"PENDING","processing_error":null,"email_error":null,"retry_count":0,"created_at":"2026-12-06T14:12:58.240498","updated_at":"2026-12-06T14:12:58.240512"}
  ```
- **Invalid Input (`POST /api/leads` -> `422 Unprocessable Entity`):**
  ```json
  {"detail":[{"type":"value_error","loc":["body","customer_name"],"msg":"Value error, customer_name cannot be empty or whitespace-only.","input":"   ","ctx":{"error":{}}},{"type":"value_error","loc":["body","email"],"msg":"value is not a valid email address: An email address must have an @-sign.","input":"bad-email","ctx":{"reason":"An email address must have an @-sign."}}]}
  ```
- **Duplicate Lead (`POST /api/leads` -> `409 Conflict`):**
  ```json
  {"detail":"A matching enquiry from this customer has already been submitted."}
  ```
- **Lead Retrieval (`GET /api/leads` -> `200 OK`):**
  Returned `{"items":[...],"total":1,"limit":20,"offset":0}`.
- **Nonexistent Lead (`GET /api/leads/999` -> `404 Not Found`):**
  ```json
  {"detail":"Lead with ID 999 was not found."}
  ```

---

## 11. Security Considerations

- `duplicate_fingerprint` is excluded from `LeadResponse` so internal hashing details are not exposed.
- `GET /api/leads` and `GET /api/leads/{id}` are documented as local-development endpoints only and must be protected with authentication before public deployment.
- SQLAlchemy parameterized ORM queries prevent SQL injection.
- `.gitignore` excludes `.env`, `*.db`, `*.db-wal`, `*.db-shm`, `*.db-journal`, `.venv/`, and `Junior_AI_Automation_Assignment.pdf`.
- All test and live verification payloads use strictly fictional data (`@example.com`).

---

## 12. Design Decisions and Alternatives

1. **JSON-array canonicalization before SHA-256** instead of `"|".join(...)`: Prevents delimiter collision if an enquiry contains `|`.
2. **Pre-check + DB `UNIQUE` constraint** instead of pre-check alone: Pre-check gives a fast clean `409`, while the DB constraint guarantees safety under concurrent submissions.
3. **Pure-Python `sqlalchemy==2.0.44` (`py3-none-any.whl`)** instead of `2.1.10`: Avoids Windows Application Control blocking the compiled `_collections_cy.pyd` extension in `2.1.10`.
4. **Placeholder columns (`email_subject`, `email_body`, `follow_up_needed`) on `leads`** instead of extra tables: Keeps the schema simple and avoids premature joins.

---

## 13. Challenges Encountered and Solutions

1. **Windows Application Control blocked `sqlalchemy 2.1.10` (`_collections_cy.pyd`):** Installed the pure-Python `sqlalchemy==2.0.44` wheel (`py3-none-any.whl`), which runs cleanly with zero blocked DLLs.
2. **`email-validator 2.4.0` rejected `.test` TLD:** Used standard RFC 2606 `@example.com` addresses for fictional test payloads.

---

## 14. Assignment Requirement Compliance

- **Module 1 (Lead Capture & API Integration):** Input validation, clear responses, Python/FastAPI processing, and Swagger docs implemented and tested (`M1-AC1` remains `IN_PROGRESS` until AI/email workflow is wired in Phases 3–4).
- **Module 4 (Database Integration):** SQLite + SQLAlchemy schema, persistence, retrieval endpoints, and duplicate protection implemented (`M4-R3`, `M4-R4`, `M4-AC1` remain `IN_PROGRESS`/`PENDING` until AI analysis and email status updates are added).
- **Module 6 (Partial):** Invalid input, missing info, database failure, and duplicate submission scenarios implemented and tested.

---

## 15. Pending Functionality

- **Phase 3:** Google Gemini API integration (`google-genai`), prompt templates, structured JSON validation, populating AI fields.
- **Phase 4:** Personalised email generation, Python SMTP / draft mode, 8-stage workflow orchestration.
- **Phase 5–8:** AI/email failure fallbacks, React + Vite frontend, optional features, 10+ enquiry test suite, screenshots, and demo video.

---

## 16. Beginner-Friendly Technical Interview Questions & Answers

1. **What is Pydantic and why use it with FastAPI?** Pydantic validates incoming JSON data using Python type hints and automatically returns `422` errors with exact field names when data is invalid.
2. **Why validate inputs before touching the database?** Rejecting bad data at the API boundary prevents corrupt records, wasted database writes, and unnecessary paid AI/email calls.
3. **Why did you preserve `enquiry_description` as submitted?** The assignment requires storing the exact original enquiry text. Stripping/lowercasing is only done on a temporary copy for duplicate fingerprinting.
4. **What is SQLAlchemy ORM?** An Object-Relational Mapper that lets us define SQL tables as Python classes (`Lead`) and avoid manual SQL string concatenation.
5. **Why use SQLite for this project?** SQLite is serverless, stores data in a single local file (`leadflow.db`), and is easy to swap for PostgreSQL later via `DATABASE_URL`.
6. **What does `check_same_thread=False` do in SQLite?** FastAPI handles requests across worker threads; this flag allows SQLAlchemy's connection pool to share SQLite connections safely across threads.
7. **What is a database session and why `try/except/finally`?** A session manages a transaction; `finally: db.close()` prevents connection leaks, and `db.rollback()` undoes failed partial writes.
8. **Why return HTTP `503` instead of `200` on a database error?** Reporting `200` when data wasn't saved is a silent failure. `503 Service Unavailable` tells the caller the save failed and can be retried.
9. **How does your duplicate detection work?** It normalizes `email`, `customer_name`, `company_name`, `service_required`, and `enquiry_description`, serializes them as JSON, and hashes them with SHA-256.
10. **Why use a database `UNIQUE` constraint in addition to an application `SELECT` check?** Two simultaneous requests could both pass the `SELECT` check before either inserts; the `UNIQUE` constraint prevents duplicates at the database level.
11. **Why not treat every `IntegrityError` as a duplicate?** An `IntegrityError` can also mean a `NOT NULL` violation or another constraint failure; checking specifically for `duplicate_fingerprint` avoids misleading `409` responses.
12. **What is the difference between `409 Conflict` and `422 Unprocessable Entity`?** `422` means the request payload itself is invalid; `409` means the payload is valid, but conflicts with an existing resource (a duplicate lead).
13. **Why hide `duplicate_fingerprint` from `LeadResponse`?** Callers don't need internal deduplication hashes; exposing only public lead fields follows least-privilege API design.
14. **Why are `GET /api/leads` endpoints marked "local development only"?** They return customer PII (names, emails, enquiries) without authentication, which would be a data leak if exposed publicly.
15. **Why use `tmp_path` in Pytest instead of `leadflow.db`?** Tests must be isolated and repeatable; using a temporary database per test guarantees tests never pollute or depend on local app data.

---

## 17. Manual Verification Commands

```powershell
# 1. Run all 18 automated tests
.\.venv\Scripts\python.exe -m pytest -v

# 2. Start the backend on port 8010
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010

# 3. Open Swagger UI in browser to test POST /api/leads, GET /api/leads, GET /api/leads/{id}
# http://127.0.0.1:8010/docs
```
