# Demonstration Video Script (3–5 Minutes) — LeadFlow AI

**Target Duration:** ~4 minutes 15 seconds (within the required 3–5 minute range)  
**Setup Before Recording:**
1. Start the FastAPI backend (`.\.venv\Scripts\uvicorn.exe backend.app.main:app --port 8010`) with a valid `GEMINI_API_KEY`, `ADMIN_TOKEN`, and `EMAIL_MODE=draft` in `.env`.
2. Start the React + Vite frontend (`npm run dev` inside `frontend/`).
3. Have a terminal window ready to show `.\.venv\Scripts\python.exe -m pytest -q`.
4. Open browser tabs to `http://localhost:5173/` and `http://localhost:8010/docs` (Swagger UI).

---

## Scene 1: Introduction & Architecture Overview (0:00 – 0:45)

- **On Screen:** `http://localhost:5173/` (NovaTech Services Public Homepage) and briefly switch to `README.md` or Swagger `/docs` (`http://localhost:8010/docs`).
- **Action:** Show the clean public homepage and navigation (`Home`, `Services`, `Contact`).
- **Narration:**
  > "Hello, I'm presenting **LeadFlow AI**, an AI-powered business lead management and automated follow-up system built with FastAPI, SQLite/SQLAlchemy, Google Gemini (`gemini-3.5-flash-lite`), and React + Vite.  
  > The application is split into two distinct interfaces: a public customer-facing website for **NovaTech Services**, and a token-protected internal employee workspace for **LeadFlow AI** operations. Every customer submission triggers an 8-stage backend pipeline: input validation, duplicate protection, SQLite persistence, Gemini structured analysis, personalised email generation, and draft or SMTP delivery."

---

## Scene 2: Public Customer Enquiry & Live AI Workflow (0:45 – 1:45)

- **On Screen:** Navigate to `http://localhost:5173/contact`.
- **Action:**
  1. Click **Submit** with empty fields first to briefly show client/server validation feedback.
  2. Fill out a detailed High-priority enquiry (e.g., Arjun Mehta, `arjun@finscale.io`, `FinScale Technologies`, `Data & AI Solutions`, mentioning a \$15,000 budget and 6-week timeline).
  3. Click **Submit Enquiry**.
  4. Show the minimal public acknowledgement card (`status: received`, Lead ID).
  5. Click **Submit Enquiry** a second time with the exact same payload to demonstrate **HTTP 409 Duplicate Protection** in action.
- **Narration:**
  > "On the public `/contact` page, invalid or missing fields are caught immediately by Pydantic validation without touching the database or Gemini API.  
  > Now let's submit a realistic enterprise AI enquiry. Notice that the public response returns only a safe, minimal acknowledgement—no internal AI scores or email drafts are ever leaked to the customer.  
  > If the customer submits the exact same enquiry again, our SHA-256 duplicate fingerprint rejects it with HTTP 409 Conflict before any duplicate database row, AI call, or email is created."

---

## Scene 3: Protected Admin Workspace & Lead Inspection (1:45 – 2:45)

- **On Screen:** Navigate to `http://localhost:5173/admin/login`.
- **Action:**
  1. Enter `ADMIN_TOKEN` and sign in to `/admin` (Business Overview).
  2. Point out the KPI cards (Total Leads, High Priority, Drafts Awaiting Approval, Follow-ups Due).
  3. Navigate to `/admin/leads`, click the newly created lead, and show:
     - Exact preserved `enquiry_description`
     - AI-classified `requested_service`, `lead_category`, `priority` (`High`), `priority_reason`, `primary_requirements`, and `summary`.
- **Narration:**
  > "Switching to the internal employee workspace at `/admin/login`, operators authenticate using `ADMIN_TOKEN`, verified on the backend with constant-time comparison.  
  > On the overview and Leads page, we can inspect the lead we just submitted. LeadFlow AI preserved the exact original customer text while Gemini extracted structured fields—service category, lead type, priority with reasoning, key requirements, and a concise summary—all validated against strict Pydantic schemas."

---

## Scene 4: Email Approval Centre, Follow-up Queue & System Monitoring (2:45 – 3:35)

- **On Screen:** Navigate to `/admin/emails`, then `/admin/follow-ups`, then `/admin/system`.
- **Action:**
  1. In `/admin/emails`, open the generated plain-text email draft, make a minor edit or click **Approve & Send / Save Draft**, and show `email_approved = true` and the `email_attempts` audit entry.
  2. In `/admin/follow-ups`, show the automatically scheduled follow-up item and resolve or toggle one item.
  3. In `/admin/system`, show the System Monitoring view (interrupted leads check & reliability controls).
- **Narration:**
  > "Because `EMAIL_MODE` is safely set to `draft` for local verification, the personalised plain-text email is saved in the Email Approval Centre. An operator can review, edit, and approve the draft, and every delivery attempt is recorded in `email_attempts`.  
  > High- and Medium-priority leads are also automatically queued in Follow-up Reminders, and `/admin/system` lets operators inspect any interrupted leads if an external service ever fails mid-flight."

---

## Scene 5: Automated Tests, Reliability & Wrap-Up (3:35 – 4:15)

- **On Screen:** Terminal window in VS Code / PowerShell.
- **Action:** Run `.\.venv\Scripts\python.exe -m pytest -q` and show `94 passed` with zero failures, plus `.\.venv\Scripts\python.exe scripts/check_secrets.py` showing `0 secret patterns found`.
- **Narration:**
  > "Finally, looking at verification: our automated Pytest suite passes all 94 tests—covering validation, duplicate detection, database failure HTTP 503 handling, malformed AI JSON fallback to `MANUAL_REVIEW`, bounded retries, SMTP mock failures, atomic send locking, and admin authentication. Our secret scan also confirms zero leaked credentials in the repository.  
  > Thank you for watching this walkthrough of LeadFlow AI."
