# LeadFlow AI

**AI-Powered Business Lead Management & Automated Follow-up System**

> **Current Project Stage:** Phase 1 — Foundation and Architecture.
> Only the foundational FastAPI skeleton (`GET /`, `GET /health`, and Swagger `/docs`) is implemented so far. Lead submission, database persistence, Gemini AI analysis, SMTP email delivery, error-handling fallbacks, and the React frontend are planned for Phases 2–6.

---

## Project Overview

LeadFlow AI automates the handling of incoming business enquiries for a technology services company:
1. Captures and validates customer enquiries via REST API and web form *(planned)*.
2. Detects duplicate submissions *(planned)*.
3. Analyses enquiries using the **Google Gemini API** (`google-genai` SDK) to extract structured JSON (requested service, category, High/Medium/Low priority, primary requirements, and summary) *(planned)*.
4. Persists leads, AI analysis, and email delivery status in **SQLite** via **SQLAlchemy** *(planned)*.
5. Generates and delivers (or saves as draft) personalised follow-up emails via **Python SMTP** *(planned)*.

---

## Folder Structure

```text
LeadFlow-AI/
├── backend/
│   └── app/
│       ├── __init__.py       # Marks backend.app as a Python package
│       ├── main.py           # FastAPI entry point (Phase 1: /, /health, /docs)
│       ├── api/              # Route handlers (Phase 2+)
│       ├── models/           # SQLAlchemy ORM database models (Phase 2+)
│       ├── schemas/          # Pydantic request/response & AI JSON schemas (Phase 2+)
│       ├── services/         # Business logic: AI, email, duplicate & workflow services (Phase 2+)
│       ├── core/             # Config, logging, and database session setup (Phase 2+)
│       └── prompts/          # Version-controlled LLM prompt templates (Phase 3+)
├── frontend/                 # React + Vite web form & dashboard (Phase 6)
├── tests/                    # Pytest automated test suite
│   └── test_health.py        # Phase 1 endpoint & Swagger tests
├── docs/                     # Project documentation
│   ├── ASSIGNMENT_REQUIREMENTS.md
│   ├── REQUIREMENTS_TRACKER.md
│   ├── ARCHITECTURE.md
│   ├── IMPLEMENTATION_ROADMAP.md
│   └── PHASE_1_REPORT.md
├── screenshots/              # Evidence screenshots for final submission (Phase 7–8)
├── .env.example              # Environment variable template (no real secrets)
├── .gitignore                # Excludes .venv, .env, DB files, caches, confidential PDF
├── requirements.txt          # Direct Python dependencies with pinned versions
└── README.md                 # Project overview and setup instructions
```

---

## Quick Start (Phase 1)

### 1. Create and Activate Virtual Environment (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies
```powershell
python -m pip install -r requirements.txt
```

### 3. Configure Environment Variables (Optional in Phase 1)
```powershell
Copy-Item .env.example .env
```
*(In Phase 1, no API keys are required to run the health-check API.)*

### 4. Run the FastAPI Server
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```
- Root endpoint: `http://127.0.0.1:8000/` -> `{"message": "LeadFlow AI is running"}`
- Health endpoint: `http://127.0.0.1:8000/health` -> `{"status": "healthy"}`
- Swagger UI: `http://127.0.0.1:8000/docs`

### 5. Run Automated Tests
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Documentation Index

- [Assignment Requirements](docs/ASSIGNMENT_REQUIREMENTS.md)
- [Requirements Traceability Matrix](docs/REQUIREMENTS_TRACKER.md)
- [System Architecture](docs/ARCHITECTURE.md)
- [Implementation Roadmap](docs/IMPLEMENTATION_ROADMAP.md)
- [Phase 1 Learning & Handover Report](docs/PHASE_1_REPORT.md)
