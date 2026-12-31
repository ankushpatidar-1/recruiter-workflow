# Recruitment workflow kit | Version 1

This package provides a reusable local workbook toolkit plus the first company module, Chaayos. It was designed to sit next to Ankush's private Excel recruitment workbench and give Anu a simple repeatable workflow. It does not install a personal skill, change a Dot's settings or deploy an app.

## Skills in this package

| Skill | When to use it |
| --- | --- |
| [Recruiter workflow](SKILL.md) | Track applications by company and job, manage tasks and log recruiting activity in the workbook. |
| [Get new candidates from Job Hai](skills/job-hai-get-candidates/SKILL.md) | Preview or import new people from a Job Hai link into the central lead sheet. Check for duplicates across jobs and companies. |

The Job Hai skill is a draft. Live imports require an authorized browser session and access to the linked Google Drive destination. Start with a preview to check the matches without writing rows.

**Included**
- scripts/recruiter.py: working command-line workbook tools for local Excel copies.
- businesses/chaayos/business.json + context.md: exact supplied interview addresses, verification flags and configurable templates.
- references/workbook-tools.md: matching worksheet headers, operation and CLI guide.
- references/external-actions.md: safe handling of Job Hai/WhatsApp/Drive connections, missing access, actual evidence and uncertain sends.
- references/production-migration.md: future PostgreSQL data model and migration plan.
- examples/: synthetic fixtures only; never send to demonstration numbers.
- tests/: local automated regression and integration tests.

**Anu's daily workflow**
1. Open Overview and select the job. Open the company’s candidate sheet, sort Application Received At from newest to oldest, filter by Job ID, use the five everyday fields and notes. Unknown fields stay blank.
2. Ask Dot to queue a specific task or manually add it to Tasks with a unique ID. Keep one global task list, not different task lists for each business.
3. Check Tasks for the current status and Activity Log for what changed. Do not claim completion until the result is verified. Anu or Dot can update the local copy using the tools; background execution requires a separately connected authorized agent.
4. Add new businesses using their own candidate sheet and company package. Record an actual vacancy first, then its applicants. Do not use the Chaayos location-only references as job IDs.

**Setup for developers**
Unzip; keep a working copy of the .xlsx in a private folder. Follow the CLI guide. Tests exercise synthetic records or a temporary copy of the actual workbook if provided. Production deployment, live Job Hai/WhatsApp/Google Drive access, automatic workbook sync and background scheduling are not included.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
# Optional integration against the delivered workbook (test copies it first):
RECRUITING_WORKBOOK=/path/to/Recruitment_Workbench_v1.xlsx python -m unittest discover -s tests -v
```

To add a company: copy businesses/chaayos to a new unique lowercase business slug. Replace company name and unique worksheet name; remove all prior company's addresses and templates before entering verified new business information. Update source notes and verification flags. The current script's phone normalization is India-first; for non-India national formats provide explicit international numbers or replace that logic with an approved country-aware normalizer. If a new sheet is created by the CLI, update Overview to include only the intended new company's counts; the current workbook overview counts Chaayos candidates. No personal data is included in this kit.
