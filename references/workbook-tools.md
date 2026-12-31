# Workbook and tools

The local .xlsx workbook is the pilot database. Start with the supplied Recruitment_Workbench_v1.xlsx; use only one canonical version. Where a shared workbook is connected, either write through the authorized provider with a version guard or export a controlled local copy and coordinate a write-back. The CLI intentionally does not authenticate to, download from or upload to a cloud service.

## Structure
- **Overview:** recruiter-facing summary; focused Job ID filter at F6.
- **Jobs:** global catalogue of actual vacancies plus explicitly labelled location references. Fields: Job ID, Company, Job title / name, Job location, Source / portal, Portal job ID, Status, Job Posted At (IST), Imported At (IST), Last sync (IST), Notes. Valid statuses: Open, On Hold, Closed, Draft and Location reference.
- **Chaayos Candidates:** one application per row, restricted to Chaayos. Fields: Application ID, Job ID, Candidate name, Phone, Salary as provided, Location, Experience, Company, Application Received At (IST), Imported At (IST), Stage, Portal candidate ID, Source, Last contact (IST), Next follow-up, Notes / latest response. Stage choices: New, Contacted, Screening, Interview Scheduled, Interviewed, Selected, Hired, Not Proceeding, On Hold. Keep a distinct sheet per business, never combine or duplicate editable application lists.
- **Tasks:** Task ID, Requested action, Status, Owner, Priority, Company, Job ID, Application ID, Created (IST), Updated (IST), Due date, Source, Result / evidence.
- **Activity Log:** Timestamp (IST), Task ID, Company, Job ID, Application ID, Action / change, Status after action, Actor, Outcome / evidence, Notes.
- **Business Context:** Category, Topic, Value / approved wording, Verification, Source / notes.

The CLI locates exact headers in the first 40 rows and refuses to mutate on schema mismatch. The pilot summary ranges cover 5,000 data rows per table; inserts beyond that are blocked until the workbook is expanded or migrated. Activity Log writes a separate row; an Excel editor could manually change it, so this is an operational convention, not an immutable security audit. Openpyxl preserves the workbook’s formulas but does not compute their cached result values. Refresh/recalculate in Excel after CLI edits. Verify charts, formulas, filters and supported validation after migration into Google Sheets. The provided workbook and CLI support the exact Chaayos schema; a new company sheet may be created from its config when the first application is imported. It receives headers, filters, freeze panes and widths. For parity with the styled original workbook, prepare a blank company sheet from the candidate template with a distinct name first. Future-company summary formulas must be explicitly configured: the initial workbook's candidate figures are Chaayos-specific.

## Repeatable CLI

Python 3.10+ required. Install pinned workbook dependency into a virtual environment. On Windows, activate the venv using its Scripts folder; on macOS/Linux use bin. Run from the package directory:

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/recruiter.py --help
python scripts/recruiter.py --workbook "Recruitment_Workbench_v1.xlsx" search --query "Mumbai"
python scripts/recruiter.py --workbook "Recruitment_Workbench_v1.xlsx" tasks --status Pending
```

Read-only commands search and tasks return JSON. Search accepts --job and --query; displays source application time descending, unknowns last. On a date-only source, the stored date retains date formatting and JSON returns the date without a made-up clock time; chronological sorting interprets it as the start of that day, not a verified clock time.

Write operations take JSON directly or @path. Use the global flags **before** the command. On the supplied workbook, use --dry-run to validate and preview results without saving; the CLI also refuses concurrent writers via a sibling lock file and checks the source file hash before replacing it atomically. This does not lock out Excel or Google Drive sync. Never sync/edit the same file from multiple writers. If a lock remains after a crash, verify the writer has stopped before removing it.

```sh
python scripts/recruiter.py --workbook "COPY.xlsx" --dry-run add-job --json @examples/job.json
python scripts/recruiter.py --workbook "COPY.xlsx" add-job --json @examples/job.json
python scripts/recruiter.py --workbook "COPY.xlsx" upsert-application --json @examples/application.json
python scripts/recruiter.py --workbook "COPY.xlsx" new-task --json @examples/task.json
python scripts/recruiter.py --workbook "COPY.xlsx" tasks --id DEMO-TASK-001
python scripts/recruiter.py --workbook "COPY.xlsx" claim DEMO-TASK-001
python scripts/recruiter.py --workbook "COPY.xlsx" draft-venue --app APP-REPLACE-WITH-ACTUAL-ID --task DEMO-TASK-001 --city mumbai
python scripts/recruiter.py --workbook "COPY.xlsx" status DEMO-TASK-001 "Needs Attention" --evidence "No authorized WhatsApp connection in this pilot."
```

The examples use synthetic data and the example task is not linked to a real candidate; to test draft-venue, create a new task with the actual synthetic Application ID returned by the import and matching Job ID. Never send to an example number. A dry-run command does not persist an ID, and the draft command does not send anything. To set Delhi venue, use --city delhi and supply --address-confirmed only after explicit current confirmation. If you know the task's last Updated (IST) value, pass --expected-updated with its ISO timestamp before status/edit/claim/cancel. Reread tasks after any intervening change.

## Key behaviors
- Stable application ID hashes company, local Job ID and normalized full phone. A known stable portal candidate ID can temporarily anchor an application with a missing/masked phone; its Phone remains blank, it cannot be messaged, and the actual phone can be added later while preserving the same Application ID. A missing/invalid phone without stable portal identity requires manual reconciliation. Portable local Job ID can be set explicitly or generated from company, source portal and stable portal job ID. Do not regenerate an existing ID. Manual job IDs take priority if already present; conflicting portal mapping blocks writes.
- Import updates the existing application for the same key. If name, phone/portal identity or source application time conflicts, stop for manual reconciliation. Repeat imports preserve Imported At, which is when this workbook first captured the record. Blank import fields do not overwrite known details. Do not replace a genuine date-only application value with a fabricated time. Job and application observations show the source’s stated precision and IST; Last sync remains blank unless the source adapter supplies an observed sync time. ISO values with a time zone are converted, and unzoned inputs are treated as IST.
- Pending → In Progress (claim), Needs Attention or Cancelled. In Progress → Completed/Needs Attention/Failed/Cancelled. Needs Attention/Failed → Pending or Cancelled. Completed and Cancelled are terminal. Editing is limited to Pending/Needs Attention/Failed; stop running work first and don't silently change recipients or job IDs. Use a new task for a changed target.
- A result/evidence note is required for Completed/Failed/Needs Attention. The CLI validates presence and structure, **not** the truth of delivery. Only the authorized external adapter/operator can verify that.
- Tasks can be listed globally by status. New tasks may supply a stable Task ID as the retry key. No automatic duplicate suppression across differently identified tasks: the external-action owner must check for an earlier identical send and uncertain delivery.
