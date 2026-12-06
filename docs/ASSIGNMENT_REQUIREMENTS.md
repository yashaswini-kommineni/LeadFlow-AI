# Assignment Requirements Analysis

**Source of Truth:** `Junior_AI_Automation_Assignment.pdf` (13 pages, Technical Assessment for **Junior AI Automation Intern**).
**Assignment Title:** AI-Powered Business Lead Management & Automated Follow-up System
**Duration:** 3 Days / 72 Hours from receipt of brief (Expected effort: ~15–20 hours of focused work)
**Total Marks:** 100 (plus up to 10 bonus marks for optional features; total score capped at 100)

---

## 1. Business Problem and Objective

### Business Problem Statement (Page 2–3)
A technology services company receives enquiries from prospective clients through the contact form on its website. For this assignment, assume a fictional company offering services such as:
- Web development
- Mobile application development
- Software integration
- Data and AI solutions
- IT consulting

*(You may define your own list of services, provided it contains at least **four distinct service categories** and an **"Other"** option.)*

Currently, the sales team handles every enquiry manually:
1. Read each incoming enquiry.
2. Identify what service the customer requires.
3. Decide whether the lead is of High, Medium, or Low priority.
4. Categorise the enquiry.
5. Prepare a suitable response.
6. Record the customer's information.
7. Track follow-ups.

This manual process is slow, inconsistent, and does not scale. Genuine high-value leads wait in the same queue as spam or vague enquiries, and customers may wait hours or days for any acknowledgement.

### Objective (Page 3)
Design and build a system that automates as much of this process as reasonably possible, with minimal manual intervention, while remaining reliable when inputs are poor or external services fail.

---

## 2. Mandatory Modules, Requirements, and Acceptance Criteria

All **six (6) modules** are mandatory.

### Module 1: Lead Capture and API Integration (Page 3)
**Objective:** Provide the entry point through which business enquiries enter the system.

**Requirements:**
- Provide a lead submission interface: a simple web form, an HTTP API endpoint, or both.
- Accept the following fields:
  - Customer name
  - Email address
  - Company name
  - Service required
  - Enquiry description
- Validate all incoming data before any further processing (e.g., required fields, email format, sensible length limits).
- Return clear, meaningful responses to the caller for both successful and failed submissions.
- Receive and process the submitted data using Python or Node.js.

**Acceptance Criteria:**
- A valid submission is accepted and passed into the workflow.
- An invalid submission is rejected with a descriptive message and is not processed further.
- Endpoint behaviour (inputs, outputs, status codes) is documented.

---

### Module 2: AI-Powered Lead Analysis (Pages 3–4)
**Objective:** Use an LLM to turn an unstructured enquiry into structured, actionable information.

**Requirements:**
- Integrate an LLM through a hosted API (such as OpenAI, Gemini, or Claude) or a locally hosted model (such as one served through Ollama).
- The AI must understand the customer's enquiry and identify the requested service.
- The AI must categorise the lead and assign a priority of **High**, **Medium**, or **Low**.
- The AI must identify the customer's primary requirements and generate a short summary of the enquiry.
- The AI response must follow a structured JSON format that you define.
- You must define and document your priority criteria (what makes a lead High, Medium, or Low) and your category list.
- Your prompts must be stored in the repository and be explainable.
- AI output must be parsed and validated before it is used anywhere else in the system.

**Illustrative JSON Output (Page 4):**
```json
{
  "requested_service": "Mobile Application Development",
  "lead_category": "New Project",
  "priority": "High",
  "priority_reason": "Defined scope, stated budget, short deadline and request for an immediate call",
  "primary_requirements": [
    "Driver and customer mobile applications",
    "Real-time delivery tracking",
    "First version within eight weeks",
    "Budget of approximately INR 8 lakh"
  ],
  "summary": "Logistics company seeking a mobile app with live delivery tracking, with budget confirmed and an eight-week timeline."
}
```
*(Fields may be renamed, added, or removed, provided output remains structured and covers every required item.)*

**Acceptance Criteria:**
- Structured output is produced consistently for a wide variety of enquiries, including vague, very short, and off-topic ones.
- Priority decisions are defensible and consistent with your documented criteria.
- Malformed or incomplete AI output never reaches the database unchecked.

---

### Module 3: Automated Email Integration (Pages 4–5)
**Objective:** Respond to every lead promptly with a relevant, personalised email.

**Requirements:**
- Integrate an email service or SMTP.
- Generate a personalised acknowledgement email that includes the customer's name and a reference to their enquiry details.
- Generate a suitable response based on the nature of the enquiry (e.g., acknowledging their specific requirement and outlining next steps).
- Either send the email automatically or generate a ready-to-review email draft. State clearly in your documentation which approach you used.
- Handle email failures properly and record the outcome of every delivery attempt.
- Email content must not make commitments the company cannot guarantee, such as exact prices or delivery dates.

**Acceptance Criteria:**
- Emails are personalised and relevant to the enquiry, not generic.
- A failed delivery does not crash the workflow or cause the lead to be lost.
- The outcome of each email attempt is visible in the stored lead record.

---

### Module 4: Database Integration (Page 5)
**Objective:** Persist every lead together with its AI analysis and processing status.

**Requirements:**
- Use SQLite, MySQL, PostgreSQL, or another suitable database.
- Design an appropriate schema, including suitable data types, a primary key, and sensible constraints.
- Store at least the following information:
  - **Lead ID:** Unique identifier for each lead
  - **Customer name:** Name provided in the submission
  - **Email:** Customer's email address
  - **Company name:** Customer's organisation
  - **Original enquiry:** The enquiry text exactly as submitted
  - **Service category:** Category determined by the AI analysis
  - **AI-generated summary:** Short summary produced by the LLM
  - **Priority:** High, Medium, or Low
  - **Timestamp:** Date and time the lead was received
  - **Email status:** State of the follow-up email (e.g., `pending`, `sent`, `failed`, or `draft`)
- You may store additional fields (e.g., primary requirements, processing errors, or retry counts).
- Update the email status after each delivery attempt.
- Provide a way to view stored leads, such as a query script, an API endpoint, or a simple view.

**Acceptance Criteria:**
- Every successfully processed lead is stored with its AI analysis.
- The schema is documented and the design choices are explainable.
- Data integrity is protected against obvious problems such as duplicate records.

---

### Module 5: Workflow Automation (Page 6)
**Objective:** Connect all modules into one complete, automated workflow.

**Expected 8-Stage Workflow:**
| Step | Stage | Expectation |
| :--- | :--- | :--- |
| 1 | Lead Submission | A new enquiry is received through the form or endpoint. |
| 2 | Data Validation | Input is checked; invalid submissions are stopped here. |
| 3 | AI Analysis | The LLM analyses the enquiry and returns structured output. |
| 4 | Lead Categorisation | Category and priority are determined from the validated analysis. |
| 5 | Database Storage | The lead and its analysis are saved. |
| 6 | Email Generation | A personalised email is prepared. |
| 7 | Email Delivery | The email is sent, or saved as a draft for review. |
| 8 | Status Update | The final email status is written back to the lead record. |

**Requirements:**
- The workflow must run end to end from a single submission with minimal manual intervention.
- The outcome of each stage must be traceable (e.g., through status fields or logs).
- A failure at any stage must be handled deliberately and must not cause silent data loss.
- Low-code tools such as n8n, Make, or Zapier may be used for orchestration, provided every step is explainable and Modules 1 and 2 remain implemented in Python or Node.js.
- Provide an architecture or workflow diagram that matches your implementation.

**Acceptance Criteria:**
- One submission triggers the complete sequence without further action.
- The diagram, README, and actual behaviour of the system are consistent.

---

### Module 6: Error Handling and Reliability (Pages 6–7)
**Objective:** Demonstrate that your system behaves sensibly when things go wrong, which is the norm in real automation.

For every scenario below, explain in `README.md` what the system does, what the user or caller sees, and what is recorded:

| Scenario | Expected Behaviour |
| :--- | :--- |
| **Invalid input** | The submission is rejected with a clear error. Nothing is stored, and no AI or email call is made. |
| **Missing customer information** | The missing or empty fields are identified specifically in the response. |
| **LLM or API failure** | Covers timeouts, rate limits, authentication errors, and service unavailability. The lead is not lost, and the system falls back gracefully (e.g., by flagging the lead for manual review). |
| **Invalid AI-generated JSON** | The problem is detected. The system recovers or falls back, and unvalidated output is never stored or acted upon. |
| **Database connection failure** | The system does not crash, does not report false success, and does not silently drop the data. |
| **Email delivery failure** | The failure is recorded in the email status. The lead and analysis remain stored and can be reviewed or retried. |
| **Duplicate lead submissions** | Duplicates are detected using a rule you define and document. Duplicate records and duplicate emails are avoided. |

**Acceptance Criteria:**
- Each scenario has been tested, and evidence (test output, logs, or screenshots) is provided.
- Fallback mechanisms are explained clearly and their trade-offs understood.

---

## 3. Optional Advanced Features (Page 7)

Not mandatory. Each completed and working feature earns up to **2 bonus marks**, to a maximum of **10 bonus marks**. Total score is capped at **100**. Quality is preferred over quantity. Mock or simulated integrations are acceptable if clearly labelled.

| # | Feature | Description |
| :--- | :--- | :--- |
| 1 | Google Sheets integration | Leads are also tracked in a Google Sheet. |
| 2 | Slack or Discord notifications | A notification is sent when a High-priority lead arrives. |
| 3 | Lead dashboard | A simple interface to view submitted leads and their status. |
| 4 | Follow-up reminders | Leads that have not received a response are identified and flagged for follow-up. |
| 5 | Retry mechanisms | Failed API or email calls are retried in a controlled manner. |
| 6 | Human approval workflow | AI-generated emails can be reviewed and approved before they are sent. |
| 7 | Logging and monitoring | Workflow activity and errors are logged in a way that supports troubleshooting. |

*(Selected for LeadFlow AI after mandatory modules: #3 Lead dashboard, #4 Follow-up reminders, #5 Retry mechanisms, #6 Human approval workflow, #7 Logging and monitoring.)*

---

## 4. Evaluation Rubric (Pages 11–12)

| Evaluation Area | Marks | Competencies Demonstrated | What Evaluators Look For |
| :--- | :---: | :--- | :--- |
| API Integration and Backend Development | 15 | Backend programming, API design, input validation | Working endpoint or form, sound validation, clear responses, clean structure. |
| AI/LLM Integration and Prompt Engineering | 20 | LLM integration, prompt design, structured output handling | Effective prompts, reliable JSON, justified priority logic, output validation. |
| Workflow Automation | 20 | Systems thinking, integration of components, process automation | Complete automated flow, traceability, minimal manual steps, consistent design. |
| Database Integration | 10 | Data modelling, persistence, data integrity | Appropriate schema, complete records, status tracking, duplicate protection. |
| Email Integration | 10 | External service integration, content generation, failure handling | Personalised and relevant emails, status tracking, handling of failures. |
| Error Handling and Reliability | 10 | Defensive programming, resilience, fallback design | Coverage of all Module 6 scenarios, sensible fallbacks, evidence of testing. |
| Code Quality and Documentation | 10 | Maintainability, security awareness, technical communication | Readable code, modular structure, secure handling of credentials, clear README. |
| Demonstration and Explanation | 5 | Communication, understanding of own work | Clear walkthrough, working demonstration, ability to justify decisions. |
| **Total** | **100** | | |

### Grading Interpretation
- **85–100 (Excellent):** Complete, reliable and well-documented system showing strong understanding. Strong candidate for progression.
- **70–84 (Good):** Working system with minor gaps in reliability or documentation. Solid practical ability.
- **55–69 (Average):** Core functionality works but with notable gaps in error handling, design or explanation.
- **40–54 (Needs Improvement):** Partially working system with significant gaps in multiple areas.
- **Below 40 (Unsatisfactory):** Incomplete or non-functional system, or limited understanding of the work submitted.

---

## 5. Expected Deliverables (Pages 9–10)

| # | Deliverable | Expectation |
| :--- | :--- | :--- |
| 1 | Complete source code | All code needed to run the system, organised logically. |
| 2 | GitHub repository link | Accessible to the evaluators, with a meaningful commit history. |
| 3 | `README.md` | Setup instructions, how to run the system, configuration, design decisions, assumptions, mocked features, and error handling explanations. |
| 4 | Architecture or workflow diagram | Shows components and the flow of data. May be included in the README as an image. |
| 5 | Database schema | Tables, fields, types, and constraints, as a diagram or description. |
| 6 | API documentation | Endpoint details, including request and response formats and error responses. |
| 7 | Screenshots | Evidence of successful executions and of error scenarios being handled. |
| 8 | Demonstration video | Approximately 3–5 minutes showing the system working end to end and explaining your approach. |
| 9 | Challenges and solutions | A short written explanation of difficulties you faced and how you solved them. |
| 10 | `.env.example` | Lists every required environment variable without real values. |

---

## 6. Security, Originality, and Transparency Guidelines (Page 12)

- **Time & Resources:** Complete within 72 hours; free tiers, local models, and mock integrations are acceptable.
- **Use of AI Tools & Originality:** AI coding assistants are permitted, but you must understand and be able to explain everything you submit (architecture, code, prompts, decisions). Copying an existing complete project without understanding is not acceptable.
- **Security & Configuration:**
  - API keys and credentials must **never** be hardcoded or uploaded to GitHub.
  - Use environment variables and provide `.env.example`.
  - Ensure **no secrets** appear in commit history.
  - Do not upload confidential assignment documents (`Junior_AI_Automation_Assignment.pdf`) or customer data to GitHub.
- **Transparency:**
  - Clearly mention any mock integrations or simulated features in `README.md`.
  - Document reasonable assumptions in `README.md`.
  - Be honest about what works and what does not.

---

## 7. Final Submission Checklist (Page 13)

### Code and Repository
- [ ] GitHub repository is accessible to the evaluators.
- [ ] Complete source code is included and runs as described in the README.
- [ ] Prompts used for the LLM are included in the repository.

### Documentation
- [ ] `README.md` explains setup, configuration, execution, and assumptions.
- [ ] Mock or simulated integrations are clearly identified.
- [ ] Architecture or workflow diagram is included.
- [ ] Database schema is documented.
- [ ] API documentation or endpoint details are included.
- [ ] Error handling and fallback mechanisms are explained.
- [ ] A short explanation of challenges faced and solutions is included.

### Evidence
- [ ] Screenshots of successful executions are included.
- [ ] Screenshots or logs of error scenarios being handled are included.
- [ ] Demonstration video of approximately 3–5 minutes is included and viewable.

### Security
- [ ] `.env.example` is provided and `.env` is excluded from the repository.
- [ ] No API keys, passwords, or other credentials appear in the code or commit history.

### Final Checks
- [ ] The complete workflow has been tested from a clean setup.
- [ ] I understand my solution and can explain it in a technical discussion.
- [ ] The submission was made within 72 hours of receiving this assignment.
