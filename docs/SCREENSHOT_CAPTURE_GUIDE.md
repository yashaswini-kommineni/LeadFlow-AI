# Screenshot Capture Guide (15 Required Screenshots)

Capture genuine screenshots of the running application into `screenshots/` using fictional data only. **Never include real API keys, `ADMIN_TOKEN` values in plain text, or real customer data.**

---

## Setup Before Capturing

1. Start the backend (`EMAIL_MODE=draft`):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010
   ```
2. Start the frontend:
   ```powershell
   cd frontend; npm run dev
   ```
3. Submit **3 varied fictional enquiries** via `http://localhost:5173/contact` so the dashboard shows `High`, `Medium`, and `Low` priorities:
   - **High:** `Aarav Sharma` (`aarav@example.com`, `Horizon Logistics`) — *Web Development*: `"We need a B2B delivery portal with budget INR 10 lakh and launch in 6 weeks."`
   - **Medium:** `Meera Iyer` (`meera@example.com`, `FinEdge Labs`) — *Software Integration*: `"We want to integrate Shopify with Zoho CRM next quarter."`
   - **Low:** `Dev Test` (`dev@example.com`, `Sample Co`) — *Other*: `"Need help."`

---

## Screenshot Checklist

| Filename | Where to Capture | What to Show |
| :--- | :--- | :--- |
| `01_customer_homepage.png` | `http://localhost:5173/` | NovaTech Services hero, about section, 6 service cards, public nav only |
| `02_company_services.png` | `http://localhost:5173/services` | All 6 service cards with CTA buttons |
| `03_customer_enquiry_form.png` | `http://localhost:5173/contact` | Filled 5-field contact form before clicking Submit |
| `04_successful_submission.png` | `http://localhost:5173/contact` | Green `"Enquiry Received (Reference #...)"` alert (no internal AI/drafts) |
| `05_admin_login.png` | `http://localhost:5173/admin/login` | Operator login screen (token masked as `••••••`) |
| `06_admin_dashboard.png` | `http://localhost:5173/admin` | Overview KPIs (`High`/`Medium`/`Low`), distribution charts, Recent Enquiries |
| `07_lead_ai_analysis.png` | `http://localhost:5173/admin/leads` | Selected High-priority lead showing AI summary, category, priority reason, requirements |
| `08_personalised_email_draft.png` | `http://localhost:5173/admin/emails` | Selected lead showing generated personalised email subject & body |
| `09_email_approval.png` | `http://localhost:5173/admin/emails` | After clicking `Approve Draft` (`APPROVED` badge + Attempt History) |
| `10_follow_up_reminders.png` | `http://localhost:5173/admin/follow-ups` | Follow-up reminders table with due times and `Mark Resolved` button |
| `11_system_monitoring.png` | `http://localhost:5173/admin/system` | Backend Healthy, Email Mode `draft`, SMTP status, Interrupted Leads `0` |
| `12_invalid_input.png` | `http://localhost:5173/contact` | Submit whitespace `customer_name` (`   `) -> red `422` validation alert |
| `13_duplicate_submission.png` | `http://localhost:5173/contact` | Re-submit identical Aarav Sharma enquiry -> red `409` duplicate alert |
| `14_error_handling.png` | `http://localhost:5173/contact` | Stop backend briefly, submit -> `"Unable to reach the LeadFlow AI backend server..."` |
| `15_automated_test_results.png` | PowerShell Terminal | Output of `.\.venv\Scripts\python.exe -m pytest -q` (`94 passed`) |
