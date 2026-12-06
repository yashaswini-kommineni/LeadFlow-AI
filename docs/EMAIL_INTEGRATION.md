# Email Integration & End-to-End Workflow Design

This document describes LeadFlow AI's Phase 4 email generation, SMTP delivery, draft mode, delivery attempt history, and reliability guarantees.

---

## 1. Configuration (`backend/app/core/config.py`)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `COMPANY_NAME` | `NovaTech Services` | Company name used in email subjects and signatures. |
| `COMPANY_EMAIL` | `sales@novatech.example.com` | Sender address in `From` header and signature. |
| `EMAIL_MODE` | `draft` | `"draft"` (safe default) saves drafts without SMTP; `"smtp"` sends via SMTP. |
| `SMTP_HOST` | `""` | SMTP server hostname (e.g., `smtp.gmail.com`). |
| `SMTP_PORT` | `587` | SMTP port (`587` for STARTTLS, `465` for SSL). |
| `SMTP_USERNAME` | `""` | SMTP login username. |
| `SMTP_PASSWORD` | `""` | SMTP login password / app password (never committed). |
| `SMTP_USE_TLS` | `true` | Enables STARTTLS upgrade after `ehlo()`. |
| `SMTP_USE_SSL` | `false` | Enables implicit SSL via `smtplib.SMTP_SSL`. |
| `SMTP_TIMEOUT_SECONDS` | `15` | Bounded socket timeout for SMTP connections. |

Missing or invalid SMTP credentials do **not** prevent FastAPI startup; they are validated only when `EMAIL_MODE=smtp` attempts delivery.

---

## 2. Deterministic Email Generation & Safety Rules

Implemented in `backend/app/services/email_service.py` (`generate_acknowledgement_email`):
- **Plain-text only:** Uses `EmailMessage.set_content(body)` for simplicity, readability, and zero HTML injection risk.
- **Header injection prevention:** `sanitize_header_value()` rejects `\r`, `\n`, and `\x00` in recipient, sender, company name, and subject headers.
- **No fabricated commitments:** Templates never invent prices, discounts, features, budgets, meeting dates, or guaranteed delivery deadlines, and explicitly note that estimates/timelines are shared only after a formal discussion.
- **Internal labels hidden:** Internal priority (`High`, `Medium`, `Low`) and `lead_category` strings are not exposed to customers.
- **Category-specific variations:** Tailored next steps for `New Project`, `Existing Project Enhancement`, `Support and Maintenance`, `Consultation`, `General Enquiry`, and `Spam or Irrelevant`.
- **Safety for `Spam or Irrelevant`:** Even when `EMAIL_MODE=smtp`, spam/irrelevant leads are **never** auto-sent; they are held as `DRAFT` for manual review.
- **Safety for `MANUAL_REVIEW` (AI failure):** Generates a polite acknowledgement using `lead.service_required` and `lead.enquiry_description` without inventing AI analysis.

---

## 3. Email Status Transitions & Attempt History

```text
PENDING -> DRAFT (in draft mode, or spam held for review)
PENDING -> SENDING -> SENT (SMTP accepted & DB committed)
PENDING -> SENDING -> FAILED (SMTP error/timeout/refusal; lead & AI preserved)
```

Every attempt is recorded in the `email_attempts` table (`id`, `lead_id` FK, `attempted_at`, `delivery_mode`, `outcome`, sanitized `error_message`) and is readable via `GET /api/leads/{lead_id}/email-attempts` (local development only).

---

## 4. SMTP Delivery Uncertainty & Reconciliation

- **SMTP Acceptance vs Inbox Delivery:** An SMTP `250 OK` response means the relay server accepted the message for queueing—it does **not** guarantee final inbox delivery (which depends on recipient servers, spam filters, or bounces).
- **Post-SMTP DB Failure:** If `send_email_via_smtp()` succeeds but `mark_email_sent()` fails to commit, the lead remains in `SENDING` and the API returns `HTTP 503` reporting an **uncertain** delivery outcome. Automatic retries are intentionally avoided here to prevent sending duplicate emails; operators can inspect leads stuck in `SENDING` for manual reconciliation.
