# Phase 1 Learning & Handover Report

**Phase:** Phase 1 — Foundation and Architecture
**Project:** LeadFlow AI — AI-Powered Business Lead Management & Automated Follow-up System

---

## 1. What Was Implemented

In Phase 1, we established the project's documentation, architecture, security baseline, folder structure, Python virtual environment, minimal FastAPI application, and automated health tests:
- Read and extracted all requirements, acceptance criteria, error scenarios, evaluation rubric, deliverables, and checklist items from `Junior_AI_Automation_Assignment.pdf` (13 pages).
- Created the Requirements Traceability Matrix (`docs/REQUIREMENTS_TRACKER.md`) with unique IDs (`M1-R1` through `SEC-01`).
- Designed and documented the system architecture, Mermaid diagrams, database schema, API endpoints, AI/email integration designs, duplicate detection rule, and error-handling strategy (`docs/ARCHITECTURE.md`).
- Created the compressed 1.5-day, 8-phase implementation roadmap (`docs/IMPLEMENTATION_ROADMAP.md`).
- Created the minimal project directory structure and `.gitignore` / `.env.example` security configuration.
- Set up a Python 3.14.5 virtual environment (`.venv`) and installed Phase 1 dependencies (`fastapi`, `uvicorn`, `pytest`, `httpx`).
- Implemented the minimal FastAPI app (`backend/app/main.py`) with `GET /`, `GET /health`, and Swagger `/docs`.
- Verified imports, live `uvicorn` startup, and automated Pytest checks.
- Initialized Git and staged Phase 1 files (commit blocked only by missing `git config user.name`).

---

## 2. Files Created or Modified

| File | Action |
| :--- | :--- |
| `.gitignore` | Created |
| `.env.example` | Created |
| `requirements.txt` | Created |
| `README.md` | Created |
| `backend/app/__init__.py` | Created |
| `backend/app/main.py` | Created |
| `backend/app/api/.gitkeep` | Created (folder placeholder) |
| `backend/app/models/.gitkeep` | Created (folder placeholder) |
| `backend/app/schemas/.gitkeep` | Created (folder placeholder) |
| `backend/app/services/.gitkeep` | Created (folder placeholder) |
| `backend/app/core/.gitkeep` | Created (folder placeholder) |
| `backend/app/prompts/.gitkeep` | Created (folder placeholder) |
| `frontend/.gitkeep` | Created (folder placeholder) |
| `screenshots/.gitkeep` | Created (folder placeholder) |
| `tests/test_health.py` | Created |
| `docs/ASSIGNMENT_REQUIREMENTS.md` | Created |
| `docs/REQUIREMENTS_TRACKER.md` | Created |
| `docs/ARCHITECTURE.md` | Created |
| `docs/IMPLEMENTATION_ROADMAP.md` | Created |
| `docs/PHASE_1_REPORT.md` | Created |

*(No existing files—including `Junior_AI_Automation_Assignment.pdf`—were modified or overwritten.)*

---

## 3. Purpose of Each File

- **`.gitignore`**: Prevents secrets (`.env`), virtual environments (`.venv/`), caches (`__pycache__/`, `.pytest_cache/`), local SQLite databases (`*.db`), `node_modules/`, and the confidential `Junior_AI_Automation_Assignment.pdf` from being committed to Git.
- **`.env.example`**: Documents all environment variables needed across Phases 2–6 using safe placeholder values.
- **`requirements.txt`**: Pins direct Python dependencies installed in Phase 1 so evaluators can reproduce the environment.
- **`README.md`**: Main entry point explaining project purpose, folder structure, setup, and run instructions.
- **`backend/app/__init__.py`**: Marks `backend/app` as an importable Python package.
- **`backend/app/main.py`**: Minimal FastAPI server exposing `GET /`, `GET /health`, and Swagger `/docs`.
- **`tests/test_health.py`**: Automated Pytest suite verifying `GET /`, `GET /health`, `/docs`, and `/openapi.json`.
- **`docs/ASSIGNMENT_REQUIREMENTS.md`**: Single-source-of-truth breakdown of the assignment PDF.
- **`docs/REQUIREMENTS_TRACKER.md`**: Traceability matrix tracking every requirement's status and test evidence.
- **`docs/ARCHITECTURE.md`**: System architecture, Mermaid diagrams, planned schema, APIs, and design trade-offs.
- **`docs/IMPLEMENTATION_ROADMAP.md`**: 8-phase, 1.5-day compressed execution plan.
- **`docs/PHASE_1_REPORT.md`**: This learning and handover report.

---

## 4. Explanation of Important Code (Line by Line)

### `backend/app/main.py`
```python
from fastapi import FastAPI
```
Imports the `FastAPI` class used to create the web API application.

```python
app = FastAPI(
    title="LeadFlow AI",
    description=(
        "AI-Powered Business Lead Management & Automated Follow-up System. "
        "Phase 1 provides the foundational API skeleton and health checks."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)
```
Instantiates the FastAPI app with metadata shown in Swagger UI (`/docs`) and ReDoc (`/redoc`).

```python
@app.get("/", tags=["Health"])
def read_root() -> dict[str, str]:
    """Return a basic status message confirming the API is running."""
    return {"message": "LeadFlow AI is running"}
```
Registers an HTTP `GET` route at `/`. Returning a Python `dict` causes FastAPI to serialize it as JSON with HTTP `200 OK`.

```python
@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Return the service health status."""
    return {"status": "healthy"}
```
Registers `GET /health` returning `{"status": "healthy"}` so automated monitors and tests can verify the service is alive.

### `tests/test_health.py`
```python
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)
```
Creates an in-memory `TestClient` (powered by `httpx`) that sends simulated HTTP requests directly to our FastAPI `app` without needing a separate running server process.

Each `test_*` function calls `client.get(...)` and asserts both `response.status_code == 200` and the exact JSON payload.

---

## 5. Technologies Used and Why

| Technology | Version | Why Chosen |
| :--- | :--- | :--- |
| **Python** | 3.14.5 | Simple, readable, first-class support for FastAPI, Pydantic, and Google Gen AI SDK. |
| **FastAPI** | 0.165.2 | High performance, automatic Pydantic request validation, and built-in Swagger `/docs`. |
| **Uvicorn** | 0.55.0 | Lightweight ASGI server for running FastAPI locally with `--reload`. |
| **Pytest** | 9.2.0 | Industry-standard, concise Python testing framework. |
| **HTTPX** | 0.29.0 | Required by FastAPI's `TestClient` for in-process endpoint testing. |
| **Node.js / npm** | v24.14.1 / 11.14.0 | Inspected and ready for Phase 6 React + Vite frontend. |
| **Git** | 2.55.0.windows.2 | Version control and clean commit history required for submission. |

---

## 6. Development Commands Executed

1. `py --version; node --version; npm --version; git --version`
2. `py -m venv .venv`
3. `.\.venv\Scripts\python.exe -m pip install --upgrade pip`
4. `.\.venv\Scripts\python.exe -m pip install fastapi uvicorn pytest httpx`
5. `.\.venv\Scripts\python.exe -c "from backend.app.main import app; print('Import OK:', app.title, app.version)"`
6. `.\.venv\Scripts\python.exe -m pytest -v`
7. Live server check on port `8010` via `uvicorn backend.app.main:app --host 127.0.0.1 --port 8010`.

---

## 7. Actual Test Results

- **Backend import check:** `Import OK: LeadFlow AI 0.1.0` (exit code `0`).
- **Pytest (`.\.venv\Scripts\python.exe -m pytest -v`):**
  - `tests/test_health.py::test_read_root` — **PASSED**
  - `tests/test_health.py::test_health_check` — **PASSED**
  - `tests/test_health.py::test_swagger_docs_accessible` — **PASSED**
  - Result: **3 passed, 1 warning in 0.64s** (warning is Starlette's `httpx` vs `httpx2` deprecation notice inside `fastapi.testclient`).
- **Live Uvicorn HTTP check (port `8010`):**
  - `GET /` -> `200 {"message":"LeadFlow AI is running"}`
  - `GET /health` -> `200 {"status":"healthy"}`
  - `GET /docs` -> `200`

---

## 8. Architecture and Design Decisions

- **Persist-before-AI reliability pattern (proposed):** Saving validated leads with `processing_status="pending"` *before* calling Gemini guarantees leads are never lost if the AI API times out or fails.
- **Modular separation (`api/`, `schemas/`, `models/`, `services/`, `prompts/`, `core/`):** Keeps HTTP routing separate from database models, validation schemas, and AI/email business logic, making each layer easy to test and explain.
- **Plain Python orchestration:** Avoids external tools like n8n/Celery/Redis so the entire backend runs with one command and is 100% testable with Pytest.

---

## 9. Assignment Requirements Addressed in Phase 1

- **Partial (`IN_PROGRESS`):** `M1-R5` (Python/FastAPI backend skeleton), `M1-AC3` / `DEL-06` (Swagger `/docs` live for health endpoints), `M5-R4` / `DEL-04` (proposed Mermaid diagrams), `DEL-05` (proposed DB schema), `DEL-01`, `DEL-02`, `DEL-03`.
- **Completed (`IMPLEMENTED`):** `DEL-10` (`.env.example`), `SEC-01` (`.gitignore` & secret hygiene).

---

## 10. Pending Requirements

All core business logic remains `PENDING` for Phases 2–8:
- `POST /api/leads`, `GET /api/leads`, `GET /api/leads/{id}` and Pydantic `LeadCreate` validation (Phase 2).
- SQLite + SQLAlchemy `Lead` model and duplicate detection (Phase 2).
- Google Gemini SDK integration, prompt templates, and AI JSON validation (Phase 3).
- Personalised email generation, Python SMTP / draft mode, and 8-stage workflow orchestration (Phase 4).
- All 7 Module 6 error-handling fallbacks and automated failure tests (Phase 5).
- React + Vite frontend and optional features (Phase 6).
- 10+ varied enquiry tests, security audit, screenshots, and demo video (Phases 7–8).

---

## 11. Problems Encountered and Solutions

1. **Windows Store `python` alias:** Running bare `python --version` triggered the Microsoft Store alias instead of Python. **Solution:** Used the Windows Python Launcher (`py`) and explicit virtual environment interpreter `.\.venv\Scripts\python.exe`.
2. **Port `8000` already in use:** Another unrelated local service was already listening on `127.0.0.1:8000`. **Solution:** Verified live startup of LeadFlow AI on port `8010` (`--port 8010`), and documented this so you know to use `--port 8001` or `8010` if `8000` is busy on your machine.

---

## 12. Possible Technical Interview Questions (with Simple Answers)

1. **Why did you choose FastAPI over Flask?**
   FastAPI automatically validates incoming JSON using Pydantic, generates interactive Swagger API documentation at `/docs`, and uses modern Python type hints—reducing boilerplate and bugs.
2. **Why is `.env.example` committed to Git while `.env` is in `.gitignore`?**
   `.env` holds real secrets (API keys, SMTP passwords) that must never be leaked in Git history. `.env.example` shows evaluators and teammates which variables are required without exposing real values.
3. **Why use `TestClient` in Pytest instead of manually testing with Postman?**
   `TestClient` runs automated tests against the FastAPI app in milliseconds without starting a separate server, making regressions immediately visible on every change.
4. **Why persist the lead to SQLite before calling the Gemini AI API?**
   External LLM APIs can time out, hit rate limits, or go down. Saving the valid lead first with a `pending` status ensures we never lose a customer's enquiry even if the AI step fails.

---

## 13. Instructions to Run and Verify Manually

1. Open PowerShell in `c:\Users\yasha\Downloads\LeadFlow-AI`.
2. Run tests:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```
3. Start the server (use `--port 8010` if port `8000` is occupied):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010
   ```
4. Open in browser:
   - `http://127.0.0.1:8010/`
   - `http://127.0.0.1:8010/health`
   - `http://127.0.0.1:8010/docs`
