# Phase 4 End-to-End Workflow Test Evidence

**Verification Scope:**
- **Automated Pytest Suite (`tests/`):** `73 passed, 0 failed, 0 skipped, 0 warnings` using isolated temporary SQLite databases and mocked Gemini / SMTP calls.
- **Live End-to-End Verification (Port `8010`, `EMAIL_MODE=draft`, Live Gemini `gemini-3.5-flash-lite`):** Executed with **fictional test data** on `http://127.0.0.1:8010/api/leads`.
- **Live SMTP Limitation:** No live SMTP credentials are configured in `.env`; therefore **real SMTP network delivery is unverified** and tested via controlled mocks only.

---

## Live End-to-End Results (`EMAIL_MODE=draft`)

| Scenario | HTTP Status | `processing_status` | `email_status` | Attempt History (`GET /api/leads/{id}/email-attempts`) |
| :--- | :---: | :--- | :--- | :--- |
| 1. New Web Project (High) — *Riya Deshmukh / KisanFresh Foods* | `201` | `ANALYZED` | `DRAFT` | 1 attempt (`delivery_mode="draft"`, `outcome="DRAFT"`) |
| 2. Support & Maintenance (Medium) — *Tarun Bansal / PaySync Tech* | `201` | `ANALYZED` | `DRAFT` | 1 attempt (`delivery_mode="draft"`, `outcome="DRAFT"`) |
| 3. Very Short / Vague (Low) — *Samira Khan / Spark Studio* | `201` | `ANALYZED` | `DRAFT` | 1 attempt (`delivery_mode="draft"`, `outcome="DRAFT"`) |
| Duplicate Submission (re-submitting #1) | `409` | — | — | No duplicate lead or email attempt created |
| Invalid Input (empty name + bad email) | `422` | — | — | Rejected before DB, AI, or email |
| Pre-existing Legacy Record (`id=1`) | `200` | `PENDING` | `PENDING` | Intact (`0` attempts) |

---

## Sample Generated Email (Live Run #1 — `New Web Project`)

**Subject:** `Thank you for your Web Development enquiry - NovaTech Services`

```text
Dear Riya Deshmukh,

Thank you for contacting NovaTech Services regarding Web Development for KisanFresh Foods.

We have reviewed your enquiry: KisanFresh Foods is looking to build a new wholesale ordering web portal that includes invoice export, with a budget of INR 10 lakh and a 6-week launch timeline.

Key points we noted from your enquiry:
- Wholesale ordering web portal
- Invoice export functionality

Our solutions team is reviewing your project requirements to prepare an initial technical perspective and suggested next steps. If helpful, we would be glad to arrange a discovery consultation once our team completes this initial review.

Please note that any timelines, scope estimates, or pricing will be shared only after a formal discussion with our team.

Best regards,
NovaTech Services
sales@novatech.example.com
```
